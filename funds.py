# -*- coding: utf-8 -*-
"""
Türk Yatırım Fonları (TEFAS) canlı veri & varlık dağılımı modülü.
Kaynak: Fintables halka açık fon sayfaları (stdlib HTTP + gömülü JSON ayrıştırma).
- Küratörlü ~30 popüler fon periyodik olarak güncellenir.
- Kullanıcı herhangi bir TEFAS fon kodunu arayıp anlık canlı inceleyebilir.
"""
import concurrent.futures
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "Connection": "close",
}

FUND_CATEGORIES = [
    {"key": "all", "label": "Tümü"},
    {"key": "hisse", "label": "Hisse Senedi"},
    {"key": "yabanci_tek", "label": "Teknoloji / Yabancı"},
    {"key": "altin_maden", "label": "Altın / Maden"},
    {"key": "para_piyasasi", "label": "Para Piyasası"},
    {"key": "degisken", "label": "Değişken / Karma"},
    {"key": "borclanma", "label": "Tahvil / Eurobond"},
    {"key": "katilim", "label": "Katılım"},
    {"key": "serbest", "label": "Serbest"},
]

CURATED_FUNDS: list[tuple[str, str, str]] = [
    # Hisse Senedi Yoğun
    ("MAC", "Marmara Capital Hisse Senedi (TL) Fonu", "hisse"),
    ("TI2", "İş Portföy BIST 30 Endeksi Hisse Senedi Fonu", "hisse"),
    ("IIH", "İstanbul Portföy Üçüncü Hisse Senedi Fonu", "hisse"),
    ("NNF", "Hedef Portföy Birinci Hisse Senedi Fonu", "hisse"),
    ("HKH", "Hedef Portföy Katılım Hisse Senedi Fonu", "hisse"),
    ("TCD", "Tacirler Portföy Değişken Fon", "degisken"),
    ("GMR", "Inveo Portföy İkinci Hisse Senedi Fonu", "hisse"),
    ("IDH", "İş Portföy BIST 100 Dışı Şirketler Hisse Fonu", "hisse"),
    ("YAS", "Yapı Kredi Portföy Koç Holding İştirak ve Hisse Fonu", "hisse"),
    ("ST1", "Strateji Portföy Birinci Hisse Senedi Fonu", "hisse"),
    # Teknoloji & Yabancı
    ("AFT", "Ak Portföy Yeni Teknolojiler Yabancı Hisse Fonu", "yabanci_tek"),
    ("YAY", "Yapı Kredi Portföy Yabancı Teknoloji Sektörü Hisse Fonu", "yabanci_tek"),
    ("AFA", "Ak Portföy Amerika Yabancı Hisse Senedi Fonu", "yabanci_tek"),
    ("IPJ", "İş Portföy Elektrikli Araçlar Karma Fonu", "yabanci_tek"),
    ("TFF", "TEB Portföy Amerika Teknoloji Yabancı BYF Fon Sepeti", "yabanci_tek"),
    ("OJT", "QNB Portföy Teknoloji Fon Sepeti Fonu", "yabanci_tek"),
    ("YTD", "Yapı Kredi Portföy Yabancı Fon Sepeti Fonu", "yabanci_tek"),
    # Altın & Kıymetli Maden
    ("TCA", "Ziraat Portföy Altın Katılım Fonu", "altin_maden"),
    ("GGK", "Garanti Portföy Altın Katılım Fonu", "altin_maden"),
    ("KZL", "Kuveyt Türk Portföy Altın Katılım Fonu", "altin_maden"),
    ("AFO", "Ak Portföy Altın Fonu", "altin_maden"),
    ("MJG", "Aktif Portföy Gümüş Fon Sepeti Fonu", "altin_maden"),
    # Para Piyasası
    ("PPN", "Nurol Portföy Para Piyasası (TL) Fonu", "para_piyasasi"),
    ("TI1", "İş Portföy Para Piyasası (TL) Fonu", "para_piyasasi"),
    ("PRY", "Pardus Portföy Para Piyasası (TL) Fonu", "para_piyasasi"),
    ("BGP", "Azimut Portföy Para Piyasası Fonu", "para_piyasasi"),
    # Değişken / Karma
    ("KUT", "Kuveyt Türk Portföy Kıymetli Madenler Katılım Fonu", "altin_maden"),
    ("SUA", "Ünlü Portföy Birinci Değişken Fon", "degisken"),
    ("IPB", "İstanbul Portföy Birinci Değişken Fon", "degisken"),
    ("OPB", "Osmanlı Portföy Birinci Değişken Fon", "degisken"),
    # Tahvil / Eurobond
    ("IPV", "İş Portföy Eurobond Borçlanma Araçları (Döviz) Fonu", "borclanma"),
    ("TBT", "TEB Portföy Orta Vadeli Borçlanma Araçları Fonu", "borclanma"),
    ("DBH", "Deniz Portföy Eurobond (Döviz) Borçlanma Araçları Fonu", "borclanma"),
    ("KUB", "Kuveyt Türk Portföy Kira Sertifikaları (Döviz) Katılım", "borclanma"),
]

CURATED_MAP = {code: (name, cat) for code, name, cat in CURATED_FUNDS}


def infer_category(name: str, allocations: list[dict] | None = None, umbrella_type: str = "") -> str:
    """Fon adına, şemsiye türüne ve varlık dağılımına göre kategori tahmin eder."""
    up = (name or "").upper()
    ut = (umbrella_type or "").upper()
    if any(k in up for k in ("ALTIN", "GÜMÜŞ", "GUMUS", "KIYMETLİ MADEN", "KIYMETLI MADEN", "EMTIA", "EMTİA")) or "KIYMETLİ MADEN" in ut:
        return "altin_maden"
    if any(k in up for k in ("PARA PİYASASI", "PARA PIYASASI", "LİKİT", "LIKIT")) or "PARA PİYASASI" in ut:
        return "para_piyasasi"
    if any(k in up for k in ("YABANCI", "TEKNOLOJİ", "TEKNOLOJI", "AMERİKA", "AMERIKA", "NASDAQ", "S&P", "AVRUPA", "ASYA", "ELEKTRİKLİ", "BLOKZİNCİR", "METAVERSE", "SİBER", "SIBER", "YAPAY ZEKA")):
        return "yabanci_tek"
    if any(k in up for k in ("EUROBOND", "BORÇLANMA", "BORCLANMA", "TAHVİL", "TAHVIL", "KİRA SERTİFİKASI", "KIRA SERTIFIKASI")) or "BORÇLANMA" in ut:
        return "borclanma"
    if "SERBEST" in ut or "SERBEST" in up:
        return "serbest"
    if "KATILIM" in ut or "KATILIM" in up:
        return "katilim"
    if "HİSSE" in ut or "HİSSE" in up or "HISSE" in up:
        return "hisse"
    if any(k in ut for k in ("DEĞİŞKEN", "KARMA", "FON SEPETİ")) or any(k in up for k in ("DEĞİŞKEN", "DEGISKEN", "KARMA", "FON SEPETİ", "FON SEPETI", "ÇOKLU", "COKLU")):
        return "degisken"
    if allocations:
        top = max(allocations, key=lambda x: x.get("value", 0), default={})
        t = (top.get("title") or "").upper()
        if "YABANCI HİSSE" in t:
            return "yabanci_tek"
        if "KIYMETLİ MADEN" in t:
            return "altin_maden"
        if "HİSSE" in t:
            return "hisse"
        if "MEVDUAT" in t or "TERS-REPO" in t or "TAKASBANK" in t:
            return "para_piyasasi"
        if "TAHVİL" in t or "EUROBOND" in t:
            return "borclanma"
    return "degisken"


def _extract_balanced_json(text: str, start_idx: int) -> str | None:
    depth = 0
    in_str = False
    esc = False
    n = len(text)
    for i in range(start_idx, n):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start_idx : i + 1]
    return None


def _decode_rsc(html: str) -> str:
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.S)
    parts = []
    for c in chunks:
        try:
            parts.append(json.loads('"' + c + '"'))
        except Exception:
            continue
    return "".join(parts)


def fetch_fund_live(code: str, timeout: int = 14) -> dict | None:
    """
    Fintables üzerinden tek bir TEFAS fonunun güncel fiyatı, getirileri,
    yatırımcı/büyüklük metrikleri, varlık dağılımı ve portföy içeriğini çeker.
    """
    clean_code = re.sub(r"[^A-Z0-9]", "", (code or "").upper().strip())
    if not clean_code or len(clean_code) > 6:
        return None

    url = f"https://fintables.com/fonlar/{clean_code}"
    html = ""
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status != 200:
                    return None
                html = resp.read().decode("utf-8", errors="ignore")
            if html:
                break
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if attempt == 0:
                time.sleep(0.5)
        except Exception:
            if attempt == 0:
                time.sleep(0.5)
    if not html:
        return None

    rsc = _decode_rsc(html)
    idx = rsc.find('"info":{"description"')
    if idx < 0:
        idx = rsc.find('"info":{')
    if idx < 0:
        return None

    info_str = _extract_balanced_json(rsc, idx + 7)
    if not info_str:
        return None
    try:
        info = json.loads(info_str)
    except Exception:
        return None

    price = info.get("price")
    if price is None:
        return None

    # Fon adı (<title>MAC fon analiz - ...</title>)
    name = CURATED_MAP.get(clean_code, (clean_code, "degisken"))[0]
    m_title = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
    if m_title:
        raw_t = re.sub(r"\s+", " ", m_title.group(1)).strip()
        if " - " in raw_t:
            cand = raw_t.split(" - ", 1)[1].strip()
            # HTML entity temizle
            cand = cand.replace("&amp;", "&").replace("&#x27;", "'").replace("&quot;", '"')
            if len(cand) > 3:
                name = cand

    # Kurucu şirket
    founder = ""
    m_f = re.search(r'Kurucu</dt>\s*<dd[^>]*>([^<]+)</dd>', html)
    if m_f:
        founder = m_f.group(1).strip()

    # Varlık dağılımı (last_asset)
    allocations = []
    for item in info.get("last_asset") or []:
        if not isinstance(item, dict):
            continue
        t = str(item.get("title") or "").strip()
        try:
            v = round(float(item.get("value") or 0.0), 2)
        except (TypeError, ValueError):
            continue
        if t and v > 0:
            allocations.append({"title": t, "value": v})
    allocations.sort(key=lambda x: x["value"], reverse=True)

    # Getiriler (1m, 3m, 6m, ytd, 1y, 3y, 5y)
    returns = {}
    for k in ("1m", "3m", "6m", "ytd", "1y", "3y", "5y"):
        node = (info.get("yield") or {}).get(k)
        if isinstance(node, dict) and node.get("yield") is not None:
            try:
                returns[k] = round(float(node["yield"]), 2)
            except (TypeError, ValueError):
                pass

    # En son açıklanan portföy hisse / enstrüman içeriği
    holdings = []
    portfolio_date = info.get("last_asset_date") or ""
    lp = info.get("latest_portfolio")
    if isinstance(lp, dict):
        if not portfolio_date and lp.get("date"):
            portfolio_date = str(lp["date"])
        raw_items = lp.get("items") or []
        for it in raw_items:
            if not isinstance(it, dict):
                continue
            h_code = str(it.get("code") or "").strip()
            try:
                w = round(float(it.get("weight") or 0.0), 2)
            except (TypeError, ValueError):
                continue
            if h_code and w > 0:
                holdings.append({"code": h_code, "weight": w, "nominal": it.get("nominal")})
        holdings.sort(key=lambda x: x["weight"], reverse=True)

    shares_active = float(info.get("shares_active") or 0)
    total_value = round(float(price) * shares_active, 2) if shares_active > 0 else None

    if clean_code in CURATED_MAP:
        category = CURATED_MAP[clean_code][1]
    else:
        category = infer_category(name, allocations)

    return {
        "code": clean_code,
        "name": name,
        "founder": founder,
        "category": category,
        "price": float(price),
        "total_value": total_value,
        "investor_count": int(info["investor_count"]) if info.get("investor_count") is not None else None,
        "market_share": float(info["market_share"]) if info.get("market_share") is not None else None,
        "management_fee": float(info["management_fee"]) if info.get("management_fee") is not None else None,
        "tax_info": str(info.get("tax_info") or "").strip(),
        "buy_valor": int(info["buy_valor"]) if info.get("buy_valor") is not None else None,
        "sell_valor": int(info["sell_valor"]) if info.get("sell_valor") is not None else None,
        "risk_level": int(info["risk"]) if info.get("risk") is not None else None,
        "returns_json": json.dumps(returns, ensure_ascii=False),
        "allocations_json": json.dumps(allocations, ensure_ascii=False),
        "holdings_json": json.dumps(holdings[:30], ensure_ascii=False),
        "portfolio_date": portfolio_date,
        "asset_date": str(info.get("last_asset_date") or portfolio_date),
        "holdings_date": str(lp.get("date") or "") if isinstance(lp, dict) else "",
        "tefas": 1 if info.get("tefas", True) else 0,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def _extract_balanced_bracket(text: str, start_idx: int, open_ch: str = "[", close_ch: str = "]") -> str | None:
    depth = 0
    in_str = False
    esc = False
    n = len(text)
    for i in range(start_idx, n):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
                if depth == 0:
                    return text[start_idx : i + 1]
    return None


def sync_all_tefas_funds(bulk_save_fn, verbose: bool = False) -> dict:
    """
    Tek istekte Fintables /fonlar/getiri üzerinden tüm TEFAS-açık yatırım fonlarını
    (~970+ fon) isim, kategori ve 1A/3A/6A/YBB/1Y/3Y/5Y getirileriyle çeker.
    """
    started = time.time()
    url = "https://fintables.com/fonlar/getiri"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as resp:
        html = resp.read().decode("utf-8", errors="ignore")
    rsc = _decode_rsc(html)

    m_arr = re.search(r'\[\{"code":"[^"]+","management_company_id":', rsc)
    if not m_arr:
        return {"total": 0, "succeeded": 0, "error": "TEFAS listesi bulunamadı"}
    start = m_arr.start()
    arr_str = _extract_balanced_bracket(rsc, start, "[", "]")
    if not arr_str:
        return {"total": 0, "succeeded": 0, "error": "JSON dizisi kapatılamadı"}
    arr = json.loads(arr_str)

    # Opsiyonel: eşlik eden günlük değişim (CP) & haftalık (YLD1w) sözlüğü
    cp_map = {}
    for m in re.finditer(r'"([A-Z0-9]{3})":\{"CP":\{"r":[^,]*,"v":(-?\d+(?:\.\d+)?|null)\}', rsc):
        code, cp_val = m.group(1), m.group(2)
        if cp_val != "null":
            try:
                cp_map[code] = round(float(cp_val), 2)
            except ValueError:
                pass

    now_iso = datetime.now(timezone.utc).isoformat()
    rows = []
    for item in arr:
        if not isinstance(item, dict) or not item.get("tefas", True):
            continue
        code = str(item.get("code") or "").upper().strip()
        title = str(item.get("title") or "").strip()
        if not code or not title:
            continue
        u_type = str(item.get("type") or "").strip()
        cat = CURATED_MAP[code][1] if code in CURATED_MAP else infer_category(title, umbrella_type=u_type)

        rets = {}
        for short_k, src_k in (
            ("1m", "yield_1m"), ("3m", "yield_3m"), ("6m", "yield_6m"),
            ("ytd", "yield_ytd"), ("1y", "yield_1y"), ("3y", "yield_3y"), ("5y", "yield_5y"),
        ):
            val = item.get(src_k)
            if val is not None:
                try:
                    rets[short_k] = round(float(val), 2)
                except (TypeError, ValueError):
                    pass
        if code in cp_map:
            rets["1d"] = cp_map[code]

        rows.append({
            "code": code,
            "name": title,
            "category": cat,
            "returns_json": json.dumps(rets, ensure_ascii=False),
            "tefas": 1,
            "updated_at": now_iso,
        })

    bulk_save_fn(rows)
    elapsed = round(time.time() - started, 2)
    if verbose:
        print(f"Tüm TEFAS kataloğu senkronize edildi: {len(rows)} fon ({elapsed} sn)")
    return {"total": len(arr), "succeeded": len(rows), "elapsed_sec": elapsed, "finished_at": now_iso}


def refresh_curated_funds(save_fn, max_workers: int = 4, verbose: bool = False) -> dict:
    """Küratörlü tüm fonları paralel olarak günceller ve save_fn(fund_dict) ile kaydeder."""
    started = time.time()
    ok_count = 0
    fail_codes = []
    codes = [c for c, _, _ in CURATED_FUNDS]

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
        fut_map = {ex.submit(fetch_fund_live, c): c for c in codes}
        for fut in concurrent.futures.as_completed(fut_map):
            code = fut_map[fut]
            try:
                res = fut.result()
            except Exception:
                res = None
            if res:
                save_fn(res)
                ok_count += 1
                if verbose:
                    alloc_n = len(json.loads(res["allocations_json"]))
                    print(f"  [OK] {code}: {res['price']:.6f} TL | varlik={alloc_n} | yatirimci={res['investor_count']}")
            else:
                fail_codes.append(code)
                if verbose:
                    print(f"  [FAIL] {code}")

    return {
        "total": len(codes),
        "succeeded": ok_count,
        "failed": len(fail_codes),
        "failed_codes": fail_codes,
        "elapsed_sec": round(time.time() - started, 2),
        "finished_at": datetime.now(timezone.utc).isoformat(),
    }


if __name__ == "__main__":
    import sys
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    from db import init_db, upsert_fund, upsert_funds_bulk_meta
    init_db()
    all_summary = sync_all_tefas_funds(upsert_funds_bulk_meta, verbose=True)
    print("Toplu TEFAS özeti:", all_summary)
    summary = refresh_curated_funds(upsert_fund, max_workers=4, verbose=True)
    print("Öne çıkan fon güncelleme özeti:", summary)
