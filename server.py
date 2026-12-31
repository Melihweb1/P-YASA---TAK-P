# -*- coding: utf-8 -*-
"""
Yüksek Güvenlikli Yerel & Mobil HTTP API Sunucusu (0.0.0.0:8080).
Güvenlik katmanları:
  - scrypt parola doğrulama + AES-256-GCM disk içi şifreleme
  - HttpOnly + SameSite=Strict oturum çerezleri (DB'de yalnızca SHA-256 özeti)
  - 5 hatalı denemede 5 dakikalık IP bazlı brute-force kilidi (HTTP 429)
  - Same-Origin CSRF doğrulaması (POST/DELETE)
  - Strict güvenlik başlıkları (CSP, X-Frame-Options: DENY, nosniff, Referrer-Policy)
"""
import http.cookies
import json
import mimetypes
import os
import socket
import sys
import threading
import time
import urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from alarms import check_alarms, pop_recent_alerts_since, send_telegram_message
from analyzer import fetch_chart_candles, run_daily_analysis
from assets import FILTER_TABS, build_catalog
from backtest import run_backtest
from coin_scanner import run_coin_scanner
from crosscheck import run_cross_check
from db import (
    add_or_update_position,
    compute_analysis_backtest,
    count_funds,
    create_alarm,
    create_or_update_auth_user,
    delete_alarm,
    delete_auth_user,
    delete_position,
    delete_session,
    get_asset_analysis,
    get_asset_history,
    get_auth_audit_logs,
    get_auth_user,
    get_cross_checks_summary,
    get_fund,
    get_latest_analysis_date,
    get_latest_coin_scan,
    get_meta,
    get_settings,
    get_valid_session,
    has_auth_user,
    init_db,
    list_alarms,
    list_auth_users,
    list_funds,
    list_portfolio_summary,
    log_auth_event,
    query_analysis,
    query_assets,
    reset_alarm,
    revoke_all_sessions,
    save_session,
    save_settings,
    set_user_totp,
    sync_catalog,
    upsert_fund,
    upsert_funds_bulk_meta,
)
from fetcher import run_crypto_fast, run_fetch
from funds import FUND_CATEGORIES, fetch_fund_live, refresh_curated_funds, sync_all_tefas_funds
from news import get_news_payload
from paper_trader import (
    get_paper_chart_markers,
    get_paper_summary,
    manual_paper_buy,
    manual_paper_sell,
    reset_paper_account,
    run_paper_cycle,
    run_paper_cycles_for_enabled_users,
    update_paper_config,
)
from security import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_HOURS,
    build_totp_uri,
    check_lockout,
    decrypt_secret,
    encrypt_secret,
    generate_totp_secret,
    hash_password,
    hash_session_token,
    new_session_token,
    record_login_failure,
    record_login_success,
    validate_password_strength,
    verify_password,
    verify_totp_code,
)

if getattr(sys, "frozen", False):
    BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(BASE_DIR, "web")

PUBLIC_STATIC_PATHS = {"/login.html", "/manifest.json", "/sw.js", "/icon-192.png", "/icon-512.png"}

REFRESH_LOCK = threading.Lock()
CRYPTO_LOCK = threading.Lock()
STATE_LOCK = threading.Lock()
STOP_EVENT = threading.Event()

AUTO_CONFIG = {
    "enabled": True,
    "full_interval_sec": 60,
    "crypto_interval_sec": 4,
    "crosscheck_interval_sec": 180,
    "coin_scan_interval_sec": 3600,
    "funds_interval_sec": 3600,
}

REFRESH_STATE = {
    "running": False,
    "crypto_running": False,
    "analysis_running": False,
    "crosscheck_running": False,
    "coin_scan_running": False,
    "funds_running": False,
    "last_result": None,
    "data_version": 1,
    "analysis_version": 1,
    "alarm_version": 1,
    "crosscheck_version": 1,
    "coin_scan_version": 1,
    "funds_version": 1,
    "next_full_ts": time.time() + AUTO_CONFIG["full_interval_sec"],
    "next_crypto_ts": time.time() + AUTO_CONFIG["crypto_interval_sec"],
    "next_crosscheck_ts": time.time() + 15,
    "next_coin_scan_ts": time.time() + 15,
    "next_funds_ts": time.time() + 8,
    "last_crypto_at": None,
    "active_port": 8080,
}


def get_lan_ips() -> list[str]:
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            ips.add(ip)
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127."):
                ips.add(ip)
    except Exception:
        pass
    return sorted(ips)


def get_public_status(last_alert_seq: int = 0) -> dict:
    now = time.time()
    new_alerts, latest_seq = pop_recent_alerts_since(last_alert_seq)
    with STATE_LOCK:
        enabled = AUTO_CONFIG["enabled"]
        full_interval = AUTO_CONFIG["full_interval_sec"]
        crypto_interval = AUTO_CONFIG["crypto_interval_sec"]
        next_full_in = max(0, int(REFRESH_STATE["next_full_ts"] - now)) if enabled else None
        next_crypto_in = max(0, int(REFRESH_STATE["next_crypto_ts"] - now)) if enabled else None
        return {
            "running": REFRESH_STATE["running"],
            "crypto_running": REFRESH_STATE["crypto_running"],
            "analysis_running": REFRESH_STATE["analysis_running"],
            "crosscheck_running": REFRESH_STATE["crosscheck_running"],
            "coin_scan_running": REFRESH_STATE["coin_scan_running"],
            "funds_running": REFRESH_STATE["funds_running"],
            "last_result": REFRESH_STATE["last_result"],
            "last_crypto_at": REFRESH_STATE["last_crypto_at"],
            "data_version": REFRESH_STATE["data_version"],
            "analysis_version": REFRESH_STATE["analysis_version"],
            "alarm_version": REFRESH_STATE["alarm_version"],
            "crosscheck_version": REFRESH_STATE["crosscheck_version"],
            "coin_scan_version": REFRESH_STATE["coin_scan_version"],
            "funds_version": REFRESH_STATE["funds_version"],
            "new_alerts": new_alerts,
            "latest_alert_seq": latest_seq,
            "auto": {
                "enabled": enabled,
                "full_interval_sec": full_interval,
                "crypto_interval_sec": crypto_interval,
                "next_full_in_sec": next_full_in,
                "next_crypto_in_sec": next_crypto_in,
            },
        }


def run_full_refresh_async(reason: str = "auto") -> bool:
    with STATE_LOCK:
        if REFRESH_STATE["running"]:
            return False
        REFRESH_STATE["running"] = True

    def _worker():
        try:
            with REFRESH_LOCK:
                res = run_fetch(verbose=(reason == "manual"))
            fired = check_alarms()
            run_paper_cycles_for_enabled_users()
            with STATE_LOCK:
                REFRESH_STATE["last_result"] = res
                REFRESH_STATE["data_version"] += 1
                if fired:
                    REFRESH_STATE["alarm_version"] += 1
                REFRESH_STATE["next_full_ts"] = time.time() + AUTO_CONFIG["full_interval_sec"]
                REFRESH_STATE["next_crypto_ts"] = time.time() + AUTO_CONFIG["crypto_interval_sec"]
        except Exception as exc:
            with STATE_LOCK:
                REFRESH_STATE["last_result"] = {"status": "failed", "error": str(exc)}
                REFRESH_STATE["next_full_ts"] = time.time() + max(30, AUTO_CONFIG["full_interval_sec"])
        finally:
            with STATE_LOCK:
                REFRESH_STATE["running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return True


def run_crosscheck_async() -> bool:
    with STATE_LOCK:
        if REFRESH_STATE["crosscheck_running"]:
            return False
        REFRESH_STATE["crosscheck_running"] = True

    def _worker():
        try:
            run_cross_check()
            with STATE_LOCK:
                REFRESH_STATE["crosscheck_version"] += 1
                REFRESH_STATE["next_crosscheck_ts"] = time.time() + AUTO_CONFIG["crosscheck_interval_sec"]
        except Exception:
            with STATE_LOCK:
                REFRESH_STATE["next_crosscheck_ts"] = time.time() + 60
        finally:
            with STATE_LOCK:
                REFRESH_STATE["crosscheck_running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return True


def run_coin_scan_async(notify: bool = True) -> bool:
    with STATE_LOCK:
        if REFRESH_STATE["coin_scan_running"]:
            return False
        REFRESH_STATE["coin_scan_running"] = True

    def _worker():
        try:
            run_coin_scanner(timeframes=["1h", "1d"], notify=notify, verbose=False)
            run_paper_cycles_for_enabled_users()
            with STATE_LOCK:
                REFRESH_STATE["coin_scan_version"] += 1
                REFRESH_STATE["next_coin_scan_ts"] = time.time() + AUTO_CONFIG["coin_scan_interval_sec"]
        except Exception:
            with STATE_LOCK:
                REFRESH_STATE["next_coin_scan_ts"] = time.time() + 600
        finally:
            with STATE_LOCK:
                REFRESH_STATE["coin_scan_running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return True


def run_funds_refresh_async() -> bool:
    with STATE_LOCK:
        if REFRESH_STATE["funds_running"]:
            return False
        REFRESH_STATE["funds_running"] = True

    def _worker():
        try:
            refresh_curated_funds(upsert_fund, max_workers=4, verbose=False)
            with STATE_LOCK:
                REFRESH_STATE["funds_version"] += 1
                REFRESH_STATE["next_funds_ts"] = time.time() + AUTO_CONFIG["funds_interval_sec"]
        except Exception:
            with STATE_LOCK:
                REFRESH_STATE["next_funds_ts"] = time.time() + 600
        finally:
            with STATE_LOCK:
                REFRESH_STATE["funds_running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return True


def run_analysis_async() -> bool:
    with STATE_LOCK:
        if REFRESH_STATE["analysis_running"]:
            return False
        REFRESH_STATE["analysis_running"] = True

    def _worker():
        try:
            with REFRESH_LOCK:
                run_daily_analysis(verbose=False)
            with STATE_LOCK:
                REFRESH_STATE["analysis_version"] += 1
        except Exception:
            pass
        finally:
            with STATE_LOCK:
                REFRESH_STATE["analysis_running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return True


_LAST_PAPER_CRYPTO_CHECK = 0.0
_CRYPTO_THREAD_STARTED = False


def run_crypto_refresh_sync() -> None:
    global _LAST_PAPER_CRYPTO_CHECK
    if not CRYPTO_LOCK.acquire(blocking=False):
        return
    with STATE_LOCK:
        REFRESH_STATE["crypto_running"] = True
    try:
        res = run_crypto_fast(verbose=False)
        updated = res.get("updated", 0)
        fired = check_alarms() if updated > 0 else []
        now = time.time()
        if updated > 0 and (now - _LAST_PAPER_CRYPTO_CHECK) >= 15.0:
            _LAST_PAPER_CRYPTO_CHECK = now
            try:
                run_paper_cycles_for_enabled_users()
            except Exception:
                pass
        with STATE_LOCK:
            if updated > 0:
                REFRESH_STATE["data_version"] += 1
                REFRESH_STATE["last_crypto_at"] = res["finished_at"]
            if fired:
                REFRESH_STATE["alarm_version"] += 1
            REFRESH_STATE["next_crypto_ts"] = time.time() + AUTO_CONFIG["crypto_interval_sec"]
    except Exception:
        with STATE_LOCK:
            REFRESH_STATE["next_crypto_ts"] = time.time() + AUTO_CONFIG["crypto_interval_sec"]
    finally:
        with STATE_LOCK:
            REFRESH_STATE["crypto_running"] = False
        CRYPTO_LOCK.release()


def crypto_refresh_loop() -> None:
    """Kripto fiyatlarını Yahoo/analiz kilitlerinden bağımsız olarak sürekli canlı günceller."""
    while not STOP_EVENT.is_set():
        with STATE_LOCK:
            enabled = AUTO_CONFIG["enabled"]
            interval = max(3, int(AUTO_CONFIG.get("crypto_interval_sec") or 4))
        if enabled:
            run_crypto_refresh_sync()
        if STOP_EVENT.wait(interval):
            break


def auto_refresh_loop() -> None:
    global _CRYPTO_THREAD_STARTED
    with STATE_LOCK:
        start_crypto_thread = not _CRYPTO_THREAD_STARTED
        if start_crypto_thread:
            _CRYPTO_THREAD_STARTED = True
    if start_crypto_thread:
        threading.Thread(target=crypto_refresh_loop, daemon=True).start()

    last_checked_day = None
    while not STOP_EVENT.wait(1.0):
        now = time.time()
        dt_now = datetime.now()
        today_str = dt_now.strftime("%Y-%m-%d")

        if last_checked_day != today_str and (dt_now.hour >= 9 or get_latest_analysis_date() is None):
            if get_latest_analysis_date() != today_str:
                last_checked_day = today_str
                run_analysis_async()
            else:
                last_checked_day = today_str

        should_full = False
        should_cc = False
        should_cs = False
        should_funds = False

        with STATE_LOCK:
            if not AUTO_CONFIG["enabled"]:
                continue
            if not REFRESH_STATE["funds_running"] and now >= REFRESH_STATE["next_funds_ts"]:
                should_funds = True
                REFRESH_STATE["next_funds_ts"] = now + AUTO_CONFIG["funds_interval_sec"]
            if not REFRESH_STATE["coin_scan_running"] and now >= REFRESH_STATE["next_coin_scan_ts"]:
                should_cs = True
                REFRESH_STATE["next_coin_scan_ts"] = now + AUTO_CONFIG["coin_scan_interval_sec"]
            if not REFRESH_STATE["crosscheck_running"] and now >= REFRESH_STATE["next_crosscheck_ts"]:
                should_cc = True
                REFRESH_STATE["next_crosscheck_ts"] = now + AUTO_CONFIG["crosscheck_interval_sec"]
            if not REFRESH_STATE["running"] and not REFRESH_STATE["analysis_running"] and now >= REFRESH_STATE["next_full_ts"]:
                should_full = True
                REFRESH_STATE["next_full_ts"] = now + AUTO_CONFIG["full_interval_sec"]

        if should_funds:
            run_funds_refresh_async()
        if should_cs:
            run_coin_scan_async(notify=True)
        if should_cc:
            run_crosscheck_async()
        if should_full:
            run_full_refresh_async(reason="auto")


def apply_security_headers(handler: BaseHTTPRequestHandler) -> None:
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("X-Frame-Options", "DENY")
    handler.send_header("Referrer-Policy", "no-referrer")
    handler.send_header("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    handler.send_header(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
    )


def send_json(handler: BaseHTTPRequestHandler, payload: dict, status: int = 200, extra_headers: list[tuple[str, str]] | None = None) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
    apply_security_headers(handler)
    if extra_headers:
        for k, v in extra_headers:
            handler.send_header(k, v)
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def read_json_body(handler: BaseHTTPRequestHandler) -> dict:
    length = int(handler.headers.get("Content-Length", "0"))
    if length <= 0 or length > 65536:
        return {}
    raw = handler.rfile.read(length).decode("utf-8", errors="replace")
    return json.loads(raw)


def serve_static(handler: BaseHTTPRequestHandler, rel_path: str) -> None:
    clean = rel_path.lstrip("/").replace("\\", "/")
    if not clean or clean == "/":
        clean = "index.html"

    full_path = os.path.normpath(os.path.join(WEB_DIR, clean))
    if not full_path.startswith(os.path.normpath(WEB_DIR)) or not os.path.isfile(full_path):
        send_json(handler, {"error": "Dosya bulunamadı"}, status=404)
        return

    mime, _ = mimetypes.guess_type(full_path)
    if full_path.endswith(".js"):
        mime = "application/javascript; charset=utf-8"
    elif full_path.endswith(".css"):
        mime = "text/css; charset=utf-8"
    elif full_path.endswith(".html"):
        mime = "text/html; charset=utf-8"
    elif not mime:
        mime = "application/manifest+json; charset=utf-8" if full_path.endswith(".json") else "application/octet-stream"

    with open(full_path, "rb") as f:
        data = f.read()

    handler.send_response(200)
    handler.send_header("Content-Type", mime)
    handler.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
    handler.send_header("Pragma", "no-cache")
    handler.send_header("Expires", "0")
    apply_security_headers(handler)
    handler.send_header("Content-Length", str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


class AppHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        return

    def _client_ip(self) -> str:
        fwd = self.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        return fwd or (self.client_address[0] if self.client_address else "unknown")

    def _is_https(self) -> bool:
        return self.headers.get("X-Forwarded-Proto", "").lower() == "https"

    def _get_session_token(self) -> str:
        raw_cookie = self.headers.get("Cookie", "")
        if not raw_cookie:
            return ""
        jar = http.cookies.SimpleCookie()
        try:
            jar.load(raw_cookie)
        except Exception:
            return ""
        morsel = jar.get(SESSION_COOKIE_NAME)
        return morsel.value if morsel else ""

    def _get_current_session(self) -> dict | None:
        tok = self._get_session_token()
        if not tok:
            return None
        return get_valid_session(hash_session_token(tok))

    def _make_session_cookie(self, raw_token: str, clear: bool = False) -> tuple[str, str]:
        if clear:
            val = f"{SESSION_COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"
        else:
            val = f"{SESSION_COOKIE_NAME}={raw_token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_TTL_HOURS * 3600}"
        if self._is_https():
            val += "; Secure"
        return ("Set-Cookie", val)

    def _check_csrf(self) -> bool:
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        if origin and host:
            parsed_o = urllib.parse.urlparse(origin)
            if parsed_o.netloc and parsed_o.netloc != host:
                return False
        return True

    def _require_auth(self) -> dict | None:
        sess = self._get_current_session()
        if not sess:
            send_json(self, {"error": "Oturum gerekli", "auth_required": True}, status=401)
            return None
        return sess

    def _is_admin(self, sess: dict) -> bool:
        u = get_auth_user(sess["username"])
        return bool(u and u.get("role", "admin") == "admin")

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        # Auth status (açık endpoint)
        if path == "/api/auth/status":
            sess = self._get_current_session()
            user = get_auth_user(sess["username"]) if sess else None
            send_json(self, {
                "configured": has_auth_user(),
                "authenticated": bool(sess),
                "username": sess["username"] if sess else None,
                "role": (user.get("role", "admin") if user else None),
            })
            return

        # Korumasız public dosyalar (login ekranı + PWA ikonlar)
        if path in PUBLIC_STATIC_PATHS:
            serve_static(self, path)
            return

        # Ana sayfa / diğer static dosyalar: giriş yoksa login.html'e yönlendir
        if not path.startswith("/api/"):
            if not self._get_current_session():
                self.send_response(302)
                self.send_header("Location", "/login.html")
                self.send_header("Cache-Control", "no-store")
                apply_security_headers(self)
                self.end_headers()
                return
            serve_static(self, path)
            return

        # Tüm diğer /api/* uç noktaları KİMLİK DOĞRULAMALI
        sess = self._require_auth()
        if not sess:
            return
        is_admin = self._is_admin(sess)

        if path == "/api/meta":
            meta = get_meta(FILTER_TABS)
            st = get_public_status()
            cc = get_cross_checks_summary()
            meta["refreshing"] = st["running"]
            meta["crypto_running"] = st["crypto_running"]
            meta["analysis_running"] = st["analysis_running"]
            meta["crosscheck_running"] = st["crosscheck_running"]
            meta["coin_scan_running"] = st["coin_scan_running"]
            meta["data_version"] = st["data_version"]
            meta["analysis_version"] = st["analysis_version"]
            meta["alarm_version"] = st["alarm_version"]
            meta["crosscheck_version"] = st["crosscheck_version"]
            meta["coin_scan_version"] = st["coin_scan_version"]
            meta["analysis_date"] = get_latest_analysis_date()
            meta["auto"] = st["auto"]
            meta["active_alarm_count"] = sum(1 for a in list_alarms(owner=sess["username"]) if a.get("active"))
            meta["funds_count"] = count_funds()
            meta["crosscheck_summary"] = cc["summary"]
            meta["username"] = sess["username"]
            meta["role"] = "admin" if is_admin else "user"
            send_json(self, meta)
            return

        if path == "/api/network":
            ips = get_lan_ips()
            port = REFRESH_STATE["active_port"]
            send_json(self, {
                "port": port,
                "local_url": f"http://127.0.0.1:{port}",
                "lan_ips": ips,
                "mobile_urls": [f"http://{ip}:{port}" for ip in ips],
            })
            return

        if path == "/api/crosscheck":
            res = get_cross_checks_summary()
            res["running"] = REFRESH_STATE["crosscheck_running"]
            send_json(self, res)
            return

        if path == "/api/coin-signals":
            af = qs.get("action", ["all"])[0]
            tf = qs.get("tf", ["1h"])[0]
            res = get_latest_coin_scan(action_filter=af, timeframe=tf)
            res["running"] = REFRESH_STATE["coin_scan_running"]
            send_json(self, res)
            return

        if path == "/api/assets":
            category = qs.get("category", ["all"])[0]
            search = qs.get("q", [""])[0]
            sort_by = qs.get("sort", ["default"])[0]
            sort_dir = qs.get("dir", ["asc"])[0]
            items = query_assets(category=category, search=search, sort_by=sort_by, sort_dir=sort_dir)
            with STATE_LOCK:
                ver = REFRESH_STATE["data_version"]
            send_json(self, {"category": category, "q": search, "count": len(items), "data_version": ver, "items": items})
            return

        if path == "/api/analysis":
            category = qs.get("category", ["all"])[0]
            search = qs.get("q", [""])[0]
            signal_f = qs.get("signal", ["all"])[0]
            sort_by = qs.get("sort", ["score"])[0]
            sort_dir = qs.get("dir", ["desc"])[0]
            res = query_analysis(category=category, search=search, signal_filter=signal_f, sort_by=sort_by, sort_dir=sort_dir)
            res["analysis_running"] = REFRESH_STATE["analysis_running"]
            res["backtest"] = compute_analysis_backtest()
            send_json(self, res)
            return

        if path == "/api/analysis/backtest":
            send_json(self, compute_analysis_backtest())
            return

        if path.startswith("/api/analysis/"):
            symbol = urllib.parse.unquote(path[len("/api/analysis/"):])
            detail = get_asset_analysis(symbol)
            if not detail:
                send_json(self, {"error": "Analiz bulunamadı"}, status=404)
                return
            send_json(self, detail)
            return

        if path.startswith("/api/chart/"):
            symbol = urllib.parse.unquote(path[len("/api/chart/"):])
            rng = qs.get("range", ["3mo"])[0]
            candles = fetch_chart_candles(symbol, range_str=rng)
            analysis = get_asset_analysis(symbol)
            history_info = get_asset_history(symbol)
            if not history_info:
                send_json(self, {"error": "Varlık bulunamadı"}, status=404)
                return
            send_json(self, {"asset": history_info["asset"], "range": rng, "candles": candles, "analysis": analysis})
            return

        if path == "/api/alarms":
            # Kullanıcı bazlı özel alarmlar; global Telegram ayarları sadece admin'e görünür
            send_json(self, {
                "items": list_alarms(owner=sess["username"]),
                "settings": get_settings(include_secrets=False) if is_admin else {"sound_enabled": True},
                "is_admin": is_admin,
            })
            return

        if path == "/api/portfolio":
            send_json(self, list_portfolio_summary(owner=sess["username"]))
            return

        if path == "/api/admin/users":
            if not is_admin:
                send_json(self, {"error": "Sadece yönetici erişebilir."}, status=403)
                return
            send_json(self, {"items": list_auth_users()})
            return

        if path == "/api/funds":
            category = qs.get("category", ["all"])[0]
            search = qs.get("q", [""])[0]
            sort_by = qs.get("sort", ["investor_count"])[0]
            sort_dir = qs.get("dir", ["desc"])[0]
            items = list_funds(category=category, search=search, sort_by=sort_by, sort_dir=sort_dir)
            with STATE_LOCK:
                f_running = REFRESH_STATE["funds_running"]
                f_ver = REFRESH_STATE["funds_version"]
            send_json(self, {
                "categories": FUND_CATEGORIES,
                "category": category,
                "q": search,
                "count": len(items),
                "total_cached": count_funds(),
                "running": f_running,
                "funds_version": f_ver,
                "items": items,
            })
            return

        if path.startswith("/api/funds/"):
            raw_code = urllib.parse.unquote(path[len("/api/funds/"):]).upper().strip()
            force_live = qs.get("refresh", ["0"])[0] == "1"
            fund = None if force_live else get_fund(raw_code)
            needs_live = (
                not fund
                or fund.get("price") is None
                or not fund.get("allocations")
            )
            if needs_live:
                live = fetch_fund_live(raw_code)
                if live:
                    upsert_fund(live)
                    fund = get_fund(raw_code)
            if not fund:
                send_json(self, {"error": f"'{raw_code}' kodlu fon bulunamadı veya veri alınamadı."}, status=404)
                return
            send_json(self, {"item": fund})
            return

        if path == "/api/paper":
            send_json(self, get_paper_summary(owner=sess["username"]))
            return

        if path.startswith("/api/paper/markers/"):
            sym = urllib.parse.unquote(path[len("/api/paper/markers/"):]).upper().strip()
            send_json(self, get_paper_chart_markers(owner=sess["username"], symbol=sym))
            return

        if path == "/api/news":
            cat = qs.get("category", ["all"])[0]
            force = qs.get("force", ["0"])[0] == "1"
            send_json(self, get_news_payload(category=cat, force=force))
            return

        if path == "/api/settings":
            if not is_admin:
                send_json(self, {"error": "Sadece yönetici erişebilir."}, status=403)
                return
            send_json(self, get_settings(include_secrets=False))
            return

        if path == "/api/auth/security-info":
            user = get_auth_user(sess["username"])
            send_json(self, {
                "username": sess["username"],
                "role": "admin" if is_admin else "user",
                "totp_enabled": bool(user and user.get("totp_enabled")),
                "audit_logs": get_auth_audit_logs(18) if is_admin else [],
            })
            return

        if path == "/api/backtest":
            sym = qs.get("symbol", ["BTC"])[0]
            strat = qs.get("strategy", ["supertrend_ema"])[0]
            rng = qs.get("range", ["1y"])[0]
            try:
                cap = max(100.0, float(qs.get("capital", ["10000"])[0]))
            except ValueError:
                cap = 10000.0
            res = run_backtest(sym, strategy=strat, range_str=rng, capital=cap)
            send_json(self, res, status=400 if "error" in res else 200)
            return

        if path == "/api/refresh-status":
            try:
                last_seq = int(qs.get("alert_seq", ["0"])[0])
            except ValueError:
                last_seq = 0
            send_json(self, get_public_status(last_alert_seq=last_seq))
            return

        send_json(self, {"error": "Bilinmeyen endpoint"}, status=404)

    def do_POST(self) -> None:
        if not self._check_csrf():
            send_json(self, {"error": "CSRF doğrulaması başarısız"}, status=403)
            return

        parsed = urllib.parse.urlparse(self.path)
        ip = self._client_ip()

        # İlk kurulum (yalnızca henüz kullanıcı yoksa!)
        if parsed.path == "/api/auth/setup":
            if has_auth_user():
                send_json(self, {"error": "Kurulum zaten tamamlanmış."}, status=403)
                return
            try:
                body = read_json_body(self)
                username = str(body.get("username", "admin")).strip().lower()
                password = str(body.get("password", ""))
                if not username or len(username) < 3:
                    send_json(self, {"error": "Kullanıcı adı en az 3 karakter olmalıdır."}, status=400)
                    return
                ok, msg = validate_password_strength(password)
                if not ok:
                    send_json(self, {"error": msg}, status=400)
                    return
                create_or_update_auth_user(username, hash_password(password))
                log_auth_event(username, ip, "setup", "ok", "İlk kurulum tamamlandı")
                raw_tok, tok_hash, exp = new_session_token()
                save_session(tok_hash, username, ip, self.headers.get("User-Agent", ""), exp)
                send_json(self, {"ok": True, "username": username}, extra_headers=[self._make_session_cookie(raw_tok)])
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        # Giriş (brute-force kilitli + opsiyonel 2FA TOTP)
        if parsed.path == "/api/auth/login":
            lock_rem = check_lockout(ip)
            if lock_rem > 0:
                send_json(self, {"error": f"Çok fazla hatalı deneme. {lock_rem} saniye sonra tekrar deneyin."}, status=429)
                return
            try:
                body = read_json_body(self)
                username = str(body.get("username", "")).strip().lower()
                password = str(body.get("password", ""))
                totp_code = str(body.get("totp_code", "")).strip()
                user = get_auth_user(username)
                if not user or not verify_password(password, user["password_hash"]):
                    rem_tries, locked_sec = record_login_failure(ip)
                    log_auth_event(username, ip, "login", "fail", "Hatalı şifre")
                    if locked_sec > 0:
                        log_auth_event(username, ip, "lockout", "blocked", f"{locked_sec}s kilit")
                        send_json(self, {"error": f"5 hatalı deneme! {locked_sec // 60} dakika kilitlendi."}, status=429)
                    else:
                        send_json(self, {"error": f"Hatalı kullanıcı adı veya şifre. Kalan deneme: {rem_tries}"}, status=401)
                    return

                # 2FA etkinse 6 haneli Authenticator kodunu doğrula
                if user.get("totp_enabled") and user.get("totp_secret_enc"):
                    if not totp_code:
                        send_json(self, {"error": "6 haneli doğrulama kodu gerekli.", "totp_required": True}, status=401)
                        return
                    secret_b32 = decrypt_secret(user["totp_secret_enc"])
                    if not verify_totp_code(secret_b32, totp_code):
                        rem_tries, locked_sec = record_login_failure(ip)
                        log_auth_event(username, ip, "login_2fa", "fail", "Geçersiz 2FA kodu")
                        send_json(self, {"error": f"Geçersiz 2FA kodu. Kalan deneme: {rem_tries}", "totp_required": True}, status=401)
                        return

                record_login_success(ip)
                log_auth_event(user["username"], ip, "login", "ok", "2FA doğrulandı" if user.get("totp_enabled") else "Şifre ile giriş")
                raw_tok, tok_hash, exp = new_session_token()
                save_session(tok_hash, user["username"], ip, self.headers.get("User-Agent", ""), exp)
                send_json(self, {"ok": True, "username": user["username"]}, extra_headers=[self._make_session_cookie(raw_tok)])
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        # Çıkış
        if parsed.path == "/api/auth/logout":
            tok = self._get_session_token()
            if tok:
                delete_session(hash_session_token(tok))
            send_json(self, {"ok": True}, extra_headers=[self._make_session_cookie("", clear=True)])
            return

        # Tüm diğer POST işlemleri kimlik doğrulaması ister
        sess = self._require_auth()
        if not sess:
            return

        if parsed.path == "/api/auth/change-password":
            try:
                body = read_json_body(self)
                cur_pw = str(body.get("current_password", ""))
                new_pw = str(body.get("new_password", ""))
                user = get_auth_user(sess["username"])
                if not user or not verify_password(cur_pw, user["password_hash"]):
                    send_json(self, {"error": "Mevcut şifre yanlış."}, status=400)
                    return
                ok, msg = validate_password_strength(new_pw)
                if not ok:
                    send_json(self, {"error": msg}, status=400)
                    return
                create_or_update_auth_user(sess["username"], hash_password(new_pw))
                revoke_all_sessions()
                raw_tok, tok_hash, exp = new_session_token()
                save_session(tok_hash, sess["username"], ip, self.headers.get("User-Agent", ""), exp)
                send_json(self, {"ok": True, "message": "Şifre güncellendi ve diğer cihazlar kapatıldı."}, extra_headers=[self._make_session_cookie(raw_tok)])
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/auth/revoke-all":
            revoke_all_sessions()
            log_auth_event(sess["username"], ip, "revoke_all", "ok", "Tüm oturumlar kapatıldı")
            send_json(self, {"ok": True}, extra_headers=[self._make_session_cookie("", clear=True)])
            return

        if parsed.path == "/api/auth/2fa/prepare":
            sec = generate_totp_secret()
            set_user_totp(sess["username"], encrypt_secret(sec), enabled=False)
            uri = build_totp_uri(sec, sess["username"])
            send_json(self, {"secret": sec, "uri": uri})
            return

        if parsed.path == "/api/auth/2fa/enable":
            try:
                body = read_json_body(self)
                code = str(body.get("code", "")).strip()
                user = get_auth_user(sess["username"])
                if not user or not user.get("totp_secret_enc"):
                    send_json(self, {"error": "Önce 2FA kurulum anahtarı oluştur."}, status=400)
                    return
                sec = decrypt_secret(user["totp_secret_enc"])
                if not verify_totp_code(sec, code):
                    send_json(self, {"error": "6 haneli kod doğrulanamadı. Telefon saatini kontrol et."}, status=400)
                    return
                set_user_totp(sess["username"], user["totp_secret_enc"], enabled=True)
                log_auth_event(sess["username"], ip, "2fa_enable", "ok", "TOTP 2FA etkinleştirildi")
                send_json(self, {"ok": True, "totp_enabled": True})
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/auth/2fa/disable":
            try:
                body = read_json_body(self)
                pw = str(body.get("password", ""))
                user = get_auth_user(sess["username"])
                if not user or not verify_password(pw, user["password_hash"]):
                    send_json(self, {"error": "Mevcut şifre yanlış."}, status=400)
                    return
                set_user_totp(sess["username"], None, enabled=False)
                log_auth_event(sess["username"], ip, "2fa_disable", "ok", "TOTP 2FA kapatıldı")
                send_json(self, {"ok": True, "totp_enabled": False})
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/crosscheck/run":
            started = run_crosscheck_async()
            send_json(self, {"started": started, "running": True}, status=202)
            return

        if parsed.path == "/api/coin-signals/run":
            started = run_coin_scan_async(notify=True)
            send_json(self, {"started": started, "running": True}, status=202)
            return

        if parsed.path == "/api/auto-config":
            try:
                body = read_json_body(self)
            except Exception:
                send_json(self, {"error": "Geçersiz JSON"}, status=400)
                return
            with STATE_LOCK:
                if "enabled" in body:
                    AUTO_CONFIG["enabled"] = bool(body["enabled"])
                if "full_interval_sec" in body:
                    try:
                        val = int(body["full_interval_sec"])
                        AUTO_CONFIG["full_interval_sec"] = max(60, min(3600, val))
                    except (TypeError, ValueError):
                        pass
                now = time.time()
                REFRESH_STATE["next_full_ts"] = now + AUTO_CONFIG["full_interval_sec"]
                REFRESH_STATE["next_crypto_ts"] = now + AUTO_CONFIG["crypto_interval_sec"]
            send_json(self, get_public_status())
            return

        if parsed.path == "/api/alarms":
            try:
                body = read_json_body(self)
                sym = str(body.get("symbol", "")).strip()
                cond = str(body.get("condition", "above")).strip()
                target = float(body.get("target_value"))
                note = str(body.get("note", ""))
                if not sym or cond not in ("above", "below", "pct_up", "pct_down"):
                    raise ValueError("Geçersiz alarm parametresi")
                item = create_alarm(sym, cond, target, note, owner=sess["username"])
                check_alarms()
                with STATE_LOCK:
                    REFRESH_STATE["alarm_version"] += 1
                send_json(self, {"item": item}, status=201)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path.startswith("/api/alarms/") and parsed.path.endswith("/reset"):
            try:
                aid = int(parsed.path[len("/api/alarms/"):-len("/reset")])
                ok = reset_alarm(aid, owner=sess["username"])
                with STATE_LOCK:
                    REFRESH_STATE["alarm_version"] += 1
                send_json(self, {"ok": ok})
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/portfolio":
            try:
                body = read_json_body(self)
                sym = str(body.get("symbol", "")).strip()
                qty = float(body.get("quantity"))
                avg = float(body.get("avg_cost"))
                note = str(body.get("note", ""))
                if not sym or qty <= 0 or avg <= 0:
                    raise ValueError("Sembol, adet ve maliyet sıfırdan büyük olmalıdır.")
                item = add_or_update_position(sym, qty, avg, note, owner=sess["username"])
                send_json(self, {"item": item}, status=201)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/admin/users":
            if not self._is_admin(sess):
                send_json(self, {"error": "Sadece yönetici kullanıcı ekleyebilir."}, status=403)
                return
            try:
                body = read_json_body(self)
                uname = str(body.get("username", "")).strip().lower()
                pw = str(body.get("password", ""))
                if not uname or len(uname) < 2 or not all(ch.isalnum() or ch in ("_", "-") for ch in uname):
                    send_json(self, {"error": "Geçerli bir kullanıcı adı gir (harf/rakam, min 2 karakter)."}, status=400)
                    return
                ok, msg = validate_password_strength(pw)
                if not ok:
                    send_json(self, {"error": msg}, status=400)
                    return
                create_or_update_auth_user(uname, hash_password(pw), role="user")
                log_auth_event(sess["username"], ip, "user_add", "ok", f"Yeni kullanıcı: {uname}")
                send_json(self, {"ok": True, "username": uname}, status=201)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/settings":
            if not self._is_admin(sess):
                send_json(self, {"error": "Sadece yönetici ayarları değiştirebilir."}, status=403)
                return
            try:
                body = read_json_body(self)
                saved = save_settings(body)
                send_json(self, saved)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/telegram/test":
            if not self._is_admin(sess):
                send_json(self, {"error": "Sadece yönetici test edebilir."}, status=403)
                return
            st = get_settings(include_secrets=True)
            ok, msg = send_telegram_message(st["telegram_token"], st["telegram_chat_id"], "🔔 Piyasa Analiz Takip: Telegram bildirimi doğrulandı!")
            send_json(self, {"ok": ok, "message": msg}, status=200 if ok else 400)
            return

        if parsed.path == "/api/analysis/run":
            started = run_analysis_async()
            send_json(self, {"started": started, "running": True}, status=202)
            return

        if parsed.path == "/api/funds/refresh":
            started = run_funds_refresh_async()
            send_json(self, {"started": started, "running": True}, status=202)
            return

        if parsed.path == "/api/paper/config":
            try:
                body = read_json_body(self)
                cfg = update_paper_config(sess["username"], body)
                send_json(self, {"config": cfg, "summary": get_paper_summary(sess["username"])})
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/paper/run":
            try:
                res = run_paper_cycle(sess["username"], force=True)
                send_json(self, res)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/paper/buy":
            try:
                body = read_json_body(self)
                sym = str(body.get("symbol", "")).strip().upper()
                amt = float(body.get("amount_try", body.get("amount_usd", 0)))
                ok, msg = manual_paper_buy(sess["username"], sym, amt)
                send_json(self, {"ok": ok, "message": msg, "summary": get_paper_summary(sess["username"])}, status=200 if ok else 400)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/paper/sell":
            try:
                body = read_json_body(self)
                sym = str(body.get("symbol", "")).strip().upper()
                ok, msg = manual_paper_sell(sess["username"], sym)
                send_json(self, {"ok": ok, "message": msg, "summary": get_paper_summary(sess["username"])}, status=200 if ok else 400)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/paper/reset":
            try:
                body = read_json_body(self)
                cap = float(body.get("initial_cash", 100000))
                send_json(self, reset_paper_account(sess["username"], cap))
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        send_json(self, {"error": "Bilinmeyen endpoint"}, status=404)

    def do_DELETE(self) -> None:
        if not self._check_csrf():
            send_json(self, {"error": "CSRF doğrulaması başarısız"}, status=403)
            return
        sess = self._require_auth()
        if not sess:
            return

        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.startswith("/api/alarms/"):
            try:
                aid = int(parsed.path[len("/api/alarms/"):])
                ok = delete_alarm(aid, owner=sess["username"])
                with STATE_LOCK:
                    REFRESH_STATE["alarm_version"] += 1
                send_json(self, {"ok": ok})
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path.startswith("/api/portfolio/"):
            try:
                pid = int(parsed.path[len("/api/portfolio/"):])
                ok = delete_position(pid, owner=sess["username"])
                send_json(self, {"ok": ok})
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path.startswith("/api/admin/users/"):
            if not self._is_admin(sess):
                send_json(self, {"error": "Sadece yönetici kullanıcı silebilir."}, status=403)
                return
            uname = urllib.parse.unquote(parsed.path[len("/api/admin/users/"):]).strip().lower()
            ok = delete_auth_user(uname)
            if ok:
                log_auth_event(sess["username"], self._client_ip(), "user_del", "ok", f"Silindi: {uname}")
            send_json(self, {"ok": ok}, status=200 if ok else 400)
            return

        send_json(self, {"error": "Bilinmeyen endpoint"}, status=404)


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    init_db()
    sync_catalog(build_catalog())

    meta = get_meta(FILTER_TABS)
    if meta["priced_count"] == 0:
        print("İlk çalıştırma: veritabanı boş, ilk piyasa verileri çekiliyor...")
        run_fetch(verbose=True)

    host = os.environ.get("PIYASA_HOST", "0.0.0.0")
    port = int(os.environ.get("PIYASA_PORT", "8080"))
    REFRESH_STATE["active_port"] = port

    scheduler = threading.Thread(target=auto_refresh_loop, daemon=True)
    scheduler.start()

    server = ThreadingHTTPServer((host, port), AppHandler)
    lan_ips = get_lan_ips()
    print("Piyasa Analiz Takip (ŞİFRELİ & KORUMALI) çalışıyor:")
    print(f"  Bilgisayar: http://127.0.0.1:{port}")
    for ip in lan_ips:
        print(f"  Mobil (Wi-Fi): http://{ip}:{port}")
    print(f"Güvenlik: scrypt + AES-256-GCM + HttpOnly oturum + 5 deneme/5 dk IP kilidi | Kurulum: {'TAMAM' if has_auth_user() else 'İLK GİRİŞTE'}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu kapatılıyor...")
    finally:
        STOP_EVENT.set()
        server.server_close()


if __name__ == "__main__":
    main()
