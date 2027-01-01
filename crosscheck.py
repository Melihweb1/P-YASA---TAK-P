# -*- coding: utf-8 -*-
"""
Çapraz Veri Doğrulama (Cross-Check) Motoru.
Aynı varlığın fiyatını bağımsız kaynaklardan çekip sapma oranını (%) hesaplar:
  - Kripto (Coin): Binance vs CoinGecko
  - Döviz & BIST: Yahoo Finance vs Truncgil Finans v4
  - Gram Altın: Truncgil TR Piyasa (GRA) vs Spot Ons + USD/TRY hesaplanan değer
"""
import json
import urllib.request
from datetime import datetime, timezone

from db import get_conn, upsert_cross_checks

TROY_OUNCE_GRAMS = 31.1034768
UA_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json,text/plain,*/*",
    "Connection": "close",
}

COIN_CHECK_MAP = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "BNB": "binancecoin",
    "SOL": "solana",
    "XRP": "ripple",
    "ADA": "cardano",
    "DOGE": "dogecoin",
    "AVAX": "avalanche-2",
    "TRX": "tron",
    "LINK": "chainlink",
}

TRUNCGIL_CHECK_MAP = {
    "USD/TRY": ("USD", "Selling"),
    "EUR/TRY": ("EUR", "Selling"),
    "GBP/TRY": ("GBP", "Selling"),
    "CHF/TRY": ("CHF", "Selling"),
    "XU100": ("XU100", "Selling"),
}


def _get_json(url: str, timeout: int = 10):
    import time
    last_err = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers=UA_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except Exception as exc:
            last_err = exc
            time.sleep(0.5 * (attempt + 1))
    raise last_err


def _classify_diff(diff_pct: float | None, is_coin: bool = False) -> str:
    if diff_pct is None:
        return "unavailable"
    ad = abs(diff_pct)
    ok_lim = 0.6 if is_coin else 1.0
    warn_lim = 2.0 if is_coin else 2.8
    if ad <= ok_lim:
        return "verified"
    if ad <= warn_lim:
        return "warning"
    return "divergent"


def run_cross_check() -> list[dict]:
    """Veritabanındaki canlı fiyatları bağımsız ikinci kaynaklarla karşılaştırır."""
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT a.symbol, a.name, a.primary_category, a.currency, a.source,
                   p.price
            FROM assets a
            INNER JOIN latest_prices p ON a.symbol = p.symbol
            WHERE p.price IS NOT NULL
            """
        ).fetchall()
    local_map = {r["symbol"]: dict(r) for r in rows}

    # 1) CoinGecko fiyatları
    cg_data = {}
    try:
        ids = ",".join(COIN_CHECK_MAP.values())
        cg_data = _get_json(
            f"https://api.coingecko.com/api/v3/simple/price?ids={ids}&vs_currencies=usd",
            timeout=10,
        ) or {}
    except Exception:
        cg_data = {}

    # 2) Truncgil Finans v4 fiyatları
    tr_data = {}
    try:
        tr_data = _get_json("https://finans.truncgil.com/v4/today.json", timeout=10) or {}
    except Exception:
        tr_data = {}

    results: list[dict] = []

    # Kripto çapraz sorgusu: Binance vs CoinGecko
    for sym, cg_id in COIN_CHECK_MAP.items():
        loc = local_map.get(sym)
        if not loc:
            continue
        p1 = float(loc["price"])
        cg_entry = cg_data.get(cg_id) or {}
        p2_raw = cg_entry.get("usd")
        p2 = float(p2_raw) if p2_raw is not None else None
        diff_pct = ((p1 - p2) / p2 * 100.0) if (p2 and p2 > 0) else None
        results.append({
            "symbol": sym,
            "name": loc["name"],
            "category": "coin",
            "currency": "USD",
            "source_a": "Binance",
            "price_a": p1,
            "source_b": "CoinGecko",
            "price_b": p2,
            "diff_pct": round(diff_pct, 3) if diff_pct is not None else None,
            "status": _classify_diff(diff_pct, is_coin=True),
            "checked_at": now_iso,
        })

    # Döviz & BIST 100 çapraz sorgusu: Yahoo vs Truncgil
    for sym, (tr_key, field) in TRUNCGIL_CHECK_MAP.items():
        loc = local_map.get(sym)
        if not loc:
            continue
        p1 = float(loc["price"])
        t_entry = tr_data.get(tr_key) or {}
        if sym.endswith("/TRY") and t_entry.get("Buying") and t_entry.get("Selling"):
            # Yahoo orta piyasa kuru verdiğinden dövizde Truncgil alış/satış ortalaması ile kıyasla
            p2 = (float(t_entry["Buying"]) + float(t_entry["Selling"])) / 2.0
        else:
            p2_raw = t_entry.get(field) or t_entry.get("Buying")
            p2 = float(p2_raw) if (p2_raw is not None and float(p2_raw) > 0) else None
        diff_pct = ((p1 - p2) / p2 * 100.0) if (p2 and p2 > 0) else None
        results.append({
            "symbol": sym,
            "name": loc["name"],
            "category": loc["primary_category"],
            "currency": loc["currency"],
            "source_a": "Yahoo Finance",
            "price_a": p1,
            "source_b": "Truncgil TR",
            "price_b": p2,
            "diff_pct": round(diff_pct, 3) if diff_pct is not None else None,
            "status": _classify_diff(diff_pct, is_coin=False),
            "checked_at": now_iso,
        })

    # Gram Altın çapraz sorgusu: Truncgil TR Piyasa vs Spot Ons Hesabı
    gau = local_map.get("GAU/TRY")
    xau = local_map.get("XAU/USD")
    usd = local_map.get("USD/TRY")
    if gau and xau and usd:
        p1 = float(gau["price"])
        p2 = (float(xau["price"]) * float(usd["price"])) / TROY_OUNCE_GRAMS
        diff_pct = ((p1 - p2) / p2 * 100.0) if p2 > 0 else None
        results.append({
            "symbol": "GAU/TRY",
            "name": gau["name"],
            "category": "altin",
            "currency": "TRY",
            "source_a": "TR Serbest Piyasa",
            "price_a": p1,
            "source_b": "Ons × USD/TRY",
            "price_b": p2,
            "diff_pct": round(diff_pct, 3) if diff_pct is not None else None,
            "status": _classify_diff(diff_pct, is_coin=False),
            "checked_at": now_iso,
        })

    if results:
        # Geçici ağ hatasında 'unavailable' olan kayıtlarla önceki doğrulanmış sonucu ezme
        valid_only = [r for r in results if r["status"] != "unavailable"]
        if valid_only:
            upsert_cross_checks(valid_only)
    return results
