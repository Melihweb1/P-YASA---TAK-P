# -*- coding: utf-8 -*-
"""
Yüksek güvenlikli kimlik doğrulama ve şifreleme katmanı:
  - Parola hashleme: scrypt (N=16384, r=8, p=1) + rastgele 16 bayt salt + constant-time compare
  - Diskte gizli veri şifreleme: AES-256-GCM (256-bit master anahtar + her değer için benzersiz 96-bit nonce)
  - Oturumlar: secrets.token_urlsafe(32), DB'de yalnızca SHA-256 hash saklanır, HttpOnly + SameSite=Strict
  - Brute-force koruması: 5 hatalı denemede IP bazlı 5 dakika kilit (HTTP 429)
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_DIR = os.path.join(BASE_DIR, "data")
KEY_PATH = os.path.join(DATA_DIR, ".master.key")
SESSION_COOKIE_NAME = "pt_session"


def load_env_file(path: str | None = None) -> int:
    """`.env` dosyasını mevcut ortam değişkenlerini ezmeden yükler."""
    candidates = [path] if path else [
        os.path.join(BASE_DIR, ".env"),
        os.path.join(DATA_DIR, ".env"),
    ]
    loaded = 0
    for p in candidates:
        if not p or not os.path.isfile(p):
            continue
        try:
            with open(p, "r", encoding="utf-8") as f:
                for raw_line in f:
                    line = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k and k not in os.environ:
                        os.environ[k] = v
                        loaded += 1
        except Exception:
            pass
    return loaded


load_env_file()

try:
    _raw_ttl = int(os.environ.get("SESSION_TTL_HOURS", "24"))
except ValueError:
    _raw_ttl = 24
SESSION_TTL_HOURS = max(1, min(168, _raw_ttl))
MAX_FAIL_ATTEMPTS = 5
LOCKOUT_SECONDS = 300  # 5 dakika
_MASTER_KEY_WARNED = False

_LOCK_TRACKER: dict[str, dict] = {}
_TRACKER_LOCK = threading.Lock()
_MASTER_KEY_CACHE: bytes | None = None


def _get_master_key() -> bytes:
    """256-bit AES master anahtarını ortam değişkeninden veya korumalı dosyadan yükler."""
    global _MASTER_KEY_CACHE
    if _MASTER_KEY_CACHE is not None:
        return _MASTER_KEY_CACHE

    env_key = os.environ.get("PIYASA_MASTER_KEY", "").strip()
    if env_key:
        raw = hashlib.sha256(env_key.encode("utf-8")).digest()
        _MASTER_KEY_CACHE = raw
        return raw

    global _MASTER_KEY_WARNED
    if not _MASTER_KEY_WARNED and (os.environ.get("RENDER") or os.environ.get("TURSO_DATABASE_URL")):
        _MASTER_KEY_WARNED = True
        print("[UYARI] PIYASA_MASTER_KEY ortam değişkeni ayarlı değil; geçici anahtar kullanılıyor.", file=sys.stderr)

    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.isfile(KEY_PATH):
        with open(KEY_PATH, "rb") as f:
            b64 = f.read().strip()
        raw = base64.b64decode(b64)
        if len(raw) == 32:
            _MASTER_KEY_CACHE = raw
            return raw

    raw = secrets.token_bytes(32)
    with open(KEY_PATH, "wb") as f:
        f.write(base64.b64encode(raw))
    try:
        os.chmod(KEY_PATH, 0o600)
    except Exception:
        pass
    _MASTER_KEY_CACHE = raw
    return raw


def encrypt_secret(plaintext: str) -> str:
    """AES-256-GCM ile şifreler -> 'enc:v1:<b64(nonce+ciphertext)>'."""
    if not plaintext:
        return ""
    key = _get_master_key()
    nonce = secrets.token_bytes(12)
    ct = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), None)
    return "enc:v1:" + base64.b64encode(nonce + ct).decode("ascii")


def decrypt_secret(stored: str) -> str:
    """AES-256-GCM şifreli değeri çözer (düz metinse geriye dönük uyumlu döner)."""
    if not stored:
        return ""
    if not stored.startswith("enc:v1:"):
        return stored
    try:
        raw = base64.b64decode(stored[7:].encode("ascii"))
        nonce, ct = raw[:12], raw[12:]
        key = _get_master_key()
        return AESGCM(key).decrypt(nonce, ct, None).decode("utf-8")
    except Exception:
        return ""


def encrypt_json(data: object) -> str:
    """Yapısal hassas verileri (ör. API anahtar çiftleri) AES-256-GCM ile şifreler."""
    return encrypt_secret(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


def decrypt_json(stored: str, default: object = None) -> object:
    """AES-256-GCM ile şifrelenmiş JSON verisini çözer."""
    raw = decrypt_secret(stored)
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


_CTRL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_SYMBOL_RE = re.compile(r"^[A-Z0-9._/\-]{1,20}$")


def sanitize_text(val: object, max_len: int = 200) -> str:
    """Kontrol karakterlerini temizler ve uzunluğu sınırlar."""
    s = _CTRL_CHARS_RE.sub("", str(val or "")).strip()
    return s[:max_len]


def sanitize_search_query(val: object, max_len: int = 80) -> str:
    """Arama çubuğu girdisini güvenli şekilde temizler."""
    return " ".join(sanitize_text(val, max_len=max_len).split())


def validate_symbol(val: object) -> str:
    """Hisse/coin/fon sembolünü doğrular; path traversal (..) ve geçersiz karakterleri reddeder."""
    s = sanitize_text(val, max_len=24).upper()
    if ".." in s or s.startswith("/") or s.endswith("/") or s.count("/") > 1:
        return ""
    return s if _SYMBOL_RE.fullmatch(s) else ""


def mask_secret(val: str) -> str:
    """Tarayıcıya gönderirken hassas anahtarı maskeler."""
    if not val:
        return ""
    if len(val) <= 8:
        return "••••••••"
    return f"{val[:4]}••••••••{val[-4:]}"


def hash_password(password: str) -> str:
    """scrypt ile tuzlu parola özeti üretir."""
    salt = secrets.token_bytes(16)
    n, r, p = 16384, 8, 1
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=32)
    return f"scrypt${n}${r}${p}${base64.b64encode(salt).decode('ascii')}${base64.b64encode(dk).decode('ascii')}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Sabit zamanlı (timing-attack korumalı) parola doğrulama."""
    if not password or not stored_hash or not stored_hash.startswith("scrypt$"):
        return False
    try:
        _, n_s, r_s, p_s, salt_b64, dk_b64 = stored_hash.split("$", 5)
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(dk_b64)
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n_s),
            r=int(r_s),
            p=int(p_s),
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def validate_password_strength(password: str) -> tuple[bool, str]:
    if not password or len(password) < 10:
        return False, "Şifre en az 10 karakter olmalıdır."
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    has_sym = any(not c.isalnum() for c in password)
    score = sum([has_upper, has_lower, has_digit, has_sym])
    if score < 3:
        return False, "Şifre büyük harf, küçük harf, rakam ve sembol türlerinden en az 3'ünü içermelidir."
    return True, "Güçlü şifre"


def new_session_token() -> tuple[str, str, str]:
    """(ham_token, sha256_hash, sonlanma_iso) döndürür."""
    raw = secrets.token_urlsafe(32)
    tok_hash = hash_session_token(raw)
    exp = (datetime.now(timezone.utc) + timedelta(hours=SESSION_TTL_HOURS)).isoformat(timespec="seconds")
    return raw, tok_hash, exp


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def check_lockout(ip: str) -> int:
    """Kilitliyse kalan saniyeyi, değilse 0 döndürür."""
    now = time.time()
    with _TRACKER_LOCK:
        entry = _LOCK_TRACKER.get(ip)
        if not entry:
            return 0
        until = entry.get("locked_until", 0.0)
        if until > now:
            return int(until - now)
        if now - entry.get("last_fail", 0.0) > LOCKOUT_SECONDS:
            _LOCK_TRACKER.pop(ip, None)
        return 0


def record_login_failure(ip: str) -> tuple[int, int]:
    """(kalan_deneme, kilit_suresi_sn) döndürür."""
    now = time.time()
    with _TRACKER_LOCK:
        entry = _LOCK_TRACKER.get(ip) or {"fails": 0, "locked_until": 0.0, "last_fail": now}
        if now - entry.get("last_fail", 0.0) > LOCKOUT_SECONDS:
            entry = {"fails": 0, "locked_until": 0.0, "last_fail": now}
        entry["fails"] += 1
        entry["last_fail"] = now
        if entry["fails"] >= MAX_FAIL_ATTEMPTS:
            entry["locked_until"] = now + LOCKOUT_SECONDS
            entry["fails"] = 0
            _LOCK_TRACKER[ip] = entry
            return 0, LOCKOUT_SECONDS
        _LOCK_TRACKER[ip] = entry
        return MAX_FAIL_ATTEMPTS - entry["fails"], 0


def record_login_success(ip: str) -> None:
    with _TRACKER_LOCK:
        _LOCK_TRACKER.pop(ip, None)


# ---------------- RFC 6238 TOTP (Google Authenticator / Authy 2FA) ----------------

def generate_totp_secret() -> str:
    """Base32 kodlanmış 160-bit TOTP gizli anahtarı üretir."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _totp_at(secret_b32: str, counter: int, digits: int = 6) -> str:
    import struct
    padded = secret_b32.strip().upper().replace(" ", "")
    padded += "=" * ((8 - len(padded) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return str(code_int).zfill(digits)


def verify_totp_code(secret_b32: str, code: str, window: int = 1, step: int = 30) -> bool:
    """±1 zaman penceresi (30 sn tolerans) ile sabit zamanlı TOTP doğrulaması."""
    clean = "".join(ch for ch in str(code or "") if ch.isdigit())
    if not secret_b32 or len(clean) != 6:
        return False
    now_step = int(time.time() // step)
    try:
        for delta in range(-window, window + 1):
            expected = _totp_at(secret_b32, now_step + delta)
            if hmac.compare_digest(expected, clean):
                return True
    except Exception:
        return False
    return False


def build_totp_uri(secret_b32: str, username: str, issuer: str = "PiyasaAnalizTakip") -> str:
    from urllib.parse import quote
    label = quote(f"{issuer}:{username}")
    return f"otpauth://totp/{label}?secret={secret_b32}&issuer={quote(issuer)}&digits=6&period=30"
