# -*- coding: utf-8 -*-
"""
Günlük ve anlık piyasa verisi çekme servisi (yalnızca Python standart kütüphanesi).
Kaynaklar:
  - Binance Public API (kripto paralar - CoinGecko yedekli)
  - Yahoo Finance Chart v8 API (BIST 30, BIST 100, Döviz, Altın/Maden Ons, Endeksler, ABD hisseleri)
  - Spot ons ve USD/TRY üzerinden Gram / Çeyrek / Yarım / Tam / Cumhuriyet Altını ve Gram Gümüş hesaplaması
"""
import csv
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from assets import COIN_LIST, DERIVED_METALS, build_catalog
from db import (
    DATA_DIR,
    get_conn,
    get_latest_price_value,
    init_db,
    normalize_tr,
    query_assets,
    sync_catalog,
    update_live_price,
    update_live_prices_bulk,
    upsert_price,
)

TROY_OUNCE_GRAMS = 31.1034768

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json,text/plain,*/*",
}

# data-api.binance.vision global olarak coğrafi engelsizdir (Railway/Render ABD sunucularında HTTP 451 vermez)
BINANCE_API_BASES = (
    "https://data-api.binance.vision",
    "https://api.binance.com",
    "https://api1.binance.com",
    "https://api2.binance.com",
    "https://api3.binance.com",
    "https://api4.binance.com",
)
_PREFERRED_BINANCE_BASE = BINANCE_API_BASES[0]
_BINANCE_BASE_LOCK = threading.Lock()

_LIVE_CRYPTO_LOCK = threading.Lock()
_LIVE_CRYPTO_FETCH_LOCK = threading.Lock()
_LIVE_CRYPTO_CACHE: dict[str, dict] = {}
_LIVE_CRYPTO_TS: float = 0.0
_LIVE_CRYPTO_AT: str | None = None
_LIVE_CRYPTO_SOURCE: str | None = None
_COINGECKO_LAST_TS: float = 0.0

COINGECKO_IDS = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "BNB": "binancecoin",
    "SOL": "solana",
    "XRP": "ripple",
    "ADA": "cardano",
    "DOGE": "dogecoin",
    "AVAX": "avalanche-2",
    "TRX": "tron",
    "DOT": "polkadot",
    "LINK": "chainlink",
    "LTC": "litecoin",
    "POL": "polygon-ecosystem-token",
    "UNI": "uniswap",
    "ATOM": "cosmos",
    "NEAR": "near",
    "APT": "aptos",
    "ARB": "arbitrum",
    "OP": "optimism",
    "SUI": "sui",
    "INJ": "injective-protocol",
    "FET": "fetch-ai",
    "RENDER": "render-token",
    "FIL": "filecoin",
    "AAVE": "aave",
    "SHIB": "shiba-inu",
    "PEPE": "pepe",
    "XLM": "stellar",
    "ALGO": "algorand",
    "HBAR": "hedera-hashgraph",
    "ETC": "ethereum-classic",
    "BCH": "bitcoin-cash",
    "ICP": "internet-computer",
    "GRT": "the-graph",
    "STX": "blockstack",
    "RUNE": "thorchain",
    "TON": "the-open-network",
    "WIF": "dogwifcoin",
    "BONK": "bonk",
    "SEI": "sei-network",
}


def http_get_json(url: str, timeout: int = 12):
    req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw)


def binance_get_json(path_and_query: str, timeout: int = 10):
    """Binance public market data endpointlerini sırayla dener (data-api.binance.vision öncelikli)."""
    global _PREFERRED_BINANCE_BASE
    with _BINANCE_BASE_LOCK:
        pref = _PREFERRED_BINANCE_BASE
    ordered = [pref] + [b for b in BINANCE_API_BASES if b != pref]
    last_err = None
    for base in ordered:
        url = f"{base}{path_and_query}"
        try:
            data = http_get_json(url, timeout=timeout)
            with _BINANCE_BASE_LOCK:
                _PREFERRED_BINANCE_BASE = base
            return data
        except urllib.error.HTTPError as exc:
            last_err = exc
            # HTTP 400 (geçersiz sembol vb.) farklı hostta da aynı olur, hemen yükselt
            if exc.code == 400:
                raise
            continue
        except Exception as exc:
            last_err = exc
            continue
    if last_err:
        raise last_err
    raise RuntimeError("Binance API erişilemedi")


def fetch_yahoo_asset(asset: dict) -> tuple[str, dict | None, str | None]:
    ticker = urllib.parse.quote(asset["source_symbol"], safe="")
    urls = [
        f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d&range=1mo",
        f"https://query2.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d&range=1mo",
    ]
    last_err = None
    for url in urls:
        try:
            data = http_get_json(url, timeout=12)
            result = (data.get("chart") or {}).get("result") or []
            if not result:
                last_err = "empty result"
                continue
            r0 = result[0]
            meta = r0.get("meta") or {}
            # Londra Borsası (.L) gibi kaynaklarda Yahoo GBp (peni = 1/100 GBP) döndürebilir.
            meta_ccy = str(meta.get("currency") or "").strip()
            price_scale = 0.01 if (meta_ccy in ("GBp", "GBX") and asset["currency"] == "GBP") else 1.0
            timestamps = r0.get("timestamp") or []
            quotes = ((r0.get("indicators") or {}).get("quote") or [{}])[0]
            closes = quotes.get("close") or []
            highs = quotes.get("high") or []
            lows = quotes.get("low") or []
            volumes = quotes.get("volume") or []

            sparkline = []
            valid_closes = []
            for idx, ts in enumerate(timestamps):
                c = closes[idx] if idx < len(closes) else None
                if c is not None and c > 0:
                    c_val = float(c) * price_scale
                    dt_str = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
                    sparkline.append({"date": dt_str, "value": c_val})
                    valid_closes.append(c_val)

            price = meta.get("regularMarketPrice")
            if price is not None:
                price = float(price) * price_scale
            elif valid_closes:
                price = valid_closes[-1]
            if price is None:
                last_err = "no price"
                continue

            # Yahoo chart meta.chartPreviousClose sometimes points to start of range (1mo),
            # so use meta.previousClose or penultimate daily close for accurate 1-day change.
            prev_close = meta.get("previousClose")
            if prev_close is not None and prev_close > 0:
                prev_close = float(prev_close) * price_scale
            else:
                if len(valid_closes) >= 2:
                    prev_close = valid_closes[-2]
                else:
                    raw_cpc = meta.get("chartPreviousClose")
                    prev_close = float(raw_cpc) * price_scale if raw_cpc else None

            day_high = meta.get("regularMarketDayHigh")
            if day_high is not None:
                day_high = float(day_high) * price_scale
            elif highs:
                last_h = next((h for h in reversed(highs) if h is not None), None)
                day_high = float(last_h) * price_scale if last_h is not None else None

            day_low = meta.get("regularMarketDayLow")
            if day_low is not None:
                day_low = float(day_low) * price_scale
            elif lows:
                last_l = next((l for l in reversed(lows) if l is not None), None)
                day_low = float(last_l) * price_scale if last_l is not None else None

            volume = meta.get("regularMarketVolume")
            if volume is None and volumes:
                last_v = next((v for v in reversed(volumes) if v is not None), None)
                volume = last_v

            return asset["symbol"], {
                "price": float(price),
                "prev_close": float(prev_close) if prev_close else None,
                "day_high": float(day_high) if day_high else None,
                "day_low": float(day_low) if day_low else None,
                "volume": float(volume) if volume is not None else None,
                "currency": asset["currency"],
                "sparkline": sparkline,
            }, None
        except Exception as exc:
            last_err = str(exc)

    return asset["symbol"], None, last_err


def fetch_binance_klines(pair: str) -> list[dict]:
    try:
        rows = binance_get_json(f"/api/v3/klines?symbol={pair}&interval=1d&limit=21", timeout=8)
        out = []
        for row in rows:
            ts_ms = int(row[0])
            close_p = float(row[4])
            dt_str = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d")
            out.append({"date": dt_str, "value": close_p})
        return out
    except Exception:
        return []


def _parse_binance_ticker_rows(rows: list, pairs: dict[str, str], results: dict[str, dict]) -> None:
    for item in rows:
        pair = item.get("symbol")
        sym = pairs.get(pair)
        if not sym:
            continue
        raw_p = item.get("lastPrice") or item.get("price")
        if not raw_p:
            continue
        price = float(raw_p)
        if price <= 0:
            continue
        prev_close = float(item["prevClosePrice"]) if item.get("prevClosePrice") else None
        if not prev_close and item.get("openPrice"):
            prev_close = float(item["openPrice"])
        results[sym] = {
            "price": price,
            "prev_close": prev_close,
            "day_high": float(item["highPrice"]) if item.get("highPrice") else None,
            "day_low": float(item["lowPrice"]) if item.get("lowPrice") else None,
            "volume": float(item["quoteVolume"]) if item.get("quoteVolume") else None,
            "currency": "USD",
            "sparkline": [],
            "_pair": pair,
        }


def _fetch_okx_spot_fallback(missing_syms: list[str]) -> dict[str, dict]:
    """OKX public spot ticker yedeği (bölge kısıtsız, saniyelik canlı veri)."""
    out: dict[str, dict] = {}
    if not missing_syms:
        return out
    wanted = {f"{s}-USDT": s for s in missing_syms}
    payload = http_get_json("https://www.okx.com/api/v5/market/tickers?instType=SPOT", timeout=10)
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        return out
    for item in rows:
        inst = item.get("instId")
        sym = wanted.get(inst)
        if not sym:
            continue
        try:
            price = float(item.get("last") or 0)
            if price <= 0:
                continue
            prev_close = float(item["open24h"]) if item.get("open24h") else None
            out[sym] = {
                "price": price,
                "prev_close": prev_close,
                "day_high": float(item["high24h"]) if item.get("high24h") else None,
                "day_low": float(item["low24h"]) if item.get("low24h") else None,
                "volume": float(item["volCcy24h"]) if item.get("volCcy24h") else None,
                "currency": "USD",
                "sparkline": [],
            }
        except (TypeError, ValueError):
            continue
    return out


def _update_live_crypto_cache(results: dict[str, dict], source: str) -> None:
    global _LIVE_CRYPTO_TS, _LIVE_CRYPTO_AT, _LIVE_CRYPTO_SOURCE
    if not results:
        return
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    now_ts = time.time()
    with _LIVE_CRYPTO_LOCK:
        for sym, info in results.items():
            _LIVE_CRYPTO_CACHE[sym] = {
                "price": float(info["price"]),
                "prev_close": info.get("prev_close"),
                "day_high": info.get("day_high"),
                "day_low": info.get("day_low"),
                "volume": info.get("volume"),
                "updated_at": now_iso,
            }
        _LIVE_CRYPTO_TS = now_ts
        _LIVE_CRYPTO_AT = now_iso
        _LIVE_CRYPTO_SOURCE = source


def _is_valid_dynamic_usdt_base(base: str) -> bool:
    """Stablecoin, fiat ve kaldıraçlı (UP/DOWN/BULL/BEAR) token'ları dinamik coin havuzundan eler."""
    excluded = {
        "USDC", "FDUSD", "TUSD", "USDP", "DAI", "EUR", "AEUR", "EURI", "USTC",
        "BUSD", "USD1", "USDE", "RLUSD", "XUSD", "WBTC", "WETH", "WBETH", "STETH",
        "USDS", "BFUSD", "PYUSD", "GBP", "TRY", "BRL", "JPY", "AUD", "ZAR", "NGN",
    }
    if not base or len(base) < 2 or len(base) > 12 or not base.isalnum():
        return False
    if base in excluded:
        return False
    for suf in ("UP", "DOWN", "BULL", "BEAR"):
        if len(base) > len(suf) + 2 and base.endswith(suf) and base[:-len(suf)] in ("BTC", "ETH", "BNB", "ADA", "XRP", "SOL", "LINK", "DOT", "AVAX", "TRX", "LTC", "SXP"):
            return False
    return True


def fetch_crypto_prices(
    with_klines: bool = True,
    extra_symbols: list[str] | None = None,
    discover_top: int = 220,
) -> tuple[dict[str, dict], list[str]]:
    """Binance'ten toplu kripto verisi + dinamik en yüksek hacimli 220+ USDT paritesi çeker."""
    global _COINGECKO_LAST_TS
    results: dict[str, dict] = {}
    errors: list[str] = []
    curated_names = {sym: name for sym, name, _pair, _aliases in COIN_LIST}
    pairs = {pair: sym for sym, _name, pair, _aliases in COIN_LIST}
    curated_syms = list(curated_names.keys())
    all_wanted_syms = list(curated_syms)
    if extra_symbols:
        for raw_s in extra_symbols:
            s = (raw_s or "").upper().strip()
            if s and s not in all_wanted_syms and "/" not in s:
                pairs[f"{s}USDT"] = s
                all_wanted_syms.append(s)

    source_used = "Binance"
    try:
        # Tüm aktif USDT paritelerini tek HTTP çağrısıyla al (~0.4 sn!)
        data = binance_get_json("/api/v3/ticker/24hr", timeout=14)
        if isinstance(data, list) and data:
            # 1) Önce küratörlü coinleri kesin ekle
            _parse_binance_ticker_rows(data, pairs, results)

            # 2) Dinamik olarak hacmi en yüksek aktif USDT paritelerini havuza ekle
            if discover_top > 0 and with_klines:
                dyn_candidates = []
                for item in data:
                    pair = str(item.get("symbol") or "")
                    if not pair.endswith("USDT"):
                        continue
                    base = pair[:-4]
                    if base in results or not _is_valid_dynamic_usdt_base(base):
                        continue
                    try:
                        p = float(item.get("lastPrice") or 0)
                        qv = float(item.get("quoteVolume") or 0)
                    except (TypeError, ValueError):
                        continue
                    if p <= 0 or qv < 250_000:
                        continue
                    dyn_candidates.append((qv, base, pair, item))
                dyn_candidates.sort(key=lambda x: x[0], reverse=True)
                slots = max(0, discover_top - len(results))
                extra_pairs = {pair: base for _qv, base, pair, _it in dyn_candidates[:slots]}
                if extra_pairs:
                    _parse_binance_ticker_rows([it for _qv, _b, _p, it in dyn_candidates[:slots]], extra_pairs, results)

            # Sparkline günlük mumlarını sadece küratörlü / ilk 42 coinde paralel çek (hızlı ve hafif!)
            if with_klines:
                kline_syms = [s for s in curated_syms if s in results][:42]
                with ThreadPoolExecutor(max_workers=8) as ex:
                    fut_map = {
                        ex.submit(fetch_binance_klines, results[sym]["_pair"]): sym
                        for sym in kline_syms
                        if "_pair" in results[sym]
                    }
                    for fut in as_completed(fut_map):
                        sym = fut_map[fut]
                        klines = fut.result()
                        if klines:
                            results[sym]["sparkline"] = klines

            for info in results.values():
                info.pop("_pair", None)
    except Exception as exc:
        errors.append(f"Binance toplu hata: {exc}")

    # 1. Yedek: OKX canlı spot ticker (coğrafi engelsiz ve hızlı)
    missing = [sym for sym in all_wanted_syms if sym not in results]
    if missing:
        try:
            okx_res = _fetch_okx_spot_fallback(missing)
            if okx_res:
                if not results:
                    source_used = "OKX"
                results.update(okx_res)
        except Exception as exc:
            errors.append(f"OKX yedek hata: {exc}")

    # 2. Yedek: CoinGecko (HTTP 429 hız sınırını aşmamak için en az 35 sn aralıkla)
    missing = [sym for sym in all_wanted_syms if sym not in results and sym in COINGECKO_IDS]
    if missing and (time.time() - _COINGECKO_LAST_TS >= 35.0):
        _COINGECKO_LAST_TS = time.time()
        try:
            ids_str = ",".join(COINGECKO_IDS[s] for s in missing)
            url = (
                f"https://api.coingecko.com/api/v3/simple/price"
                f"?ids={ids_str}&vs_currencies=usd&include_24hr_change=true&include_24hr_vol=true"
            )
            cg = http_get_json(url, timeout=12)
            for sym in missing:
                cg_id = COINGECKO_IDS[sym]
                entry = cg.get(cg_id)
                if not entry or entry.get("usd") is None:
                    continue
                price = float(entry["usd"])
                chg_pct = entry.get("usd_24h_change")
                prev_close = None
                if chg_pct is not None and chg_pct > -100:
                    prev_close = price / (1.0 + (float(chg_pct) / 100.0))
                if not results:
                    source_used = "CoinGecko"
                results[sym] = {
                    "price": price,
                    "prev_close": prev_close,
                    "day_high": None,
                    "day_low": None,
                    "volume": float(entry["usd_24h_vol"]) if entry.get("usd_24h_vol") is not None else None,
                    "currency": "USD",
                    "sparkline": [],
                }
        except Exception as exc:
            errors.append(f"CoinGecko yedek hata: {exc}")

    if results:
        _update_live_crypto_cache(results, source_used)

    return results, errors


def get_live_crypto_prices(symbols: list[str] | None = None, max_age_sec: float = 4.0) -> tuple[dict[str, float], str | None, str | None]:
    """
    Bellek içi canlı kripto fiyat önbelleğinden güncel USD fiyatlarını döndürür.
    Önbellek max_age_sec'ten eskiyse veya istenen coin yoksa anında canlı çeker.
    """
    wanted = [s.upper().strip() for s in (symbols or []) if s and s.strip()]
    now = time.time()
    with _LIVE_CRYPTO_LOCK:
        stale = (now - _LIVE_CRYPTO_TS) > max_age_sec or not _LIVE_CRYPTO_CACHE
        missing = [s for s in wanted if s not in _LIVE_CRYPTO_CACHE]

    if stale or missing:
        if _LIVE_CRYPTO_FETCH_LOCK.acquire(timeout=6):
            try:
                now2 = time.time()
                with _LIVE_CRYPTO_LOCK:
                    still_stale = (now2 - _LIVE_CRYPTO_TS) > max_age_sec or not _LIVE_CRYPTO_CACHE
                    still_missing = [s for s in wanted if s not in _LIVE_CRYPTO_CACHE]
                if still_stale or still_missing:
                    fetch_crypto_prices(with_klines=False, extra_symbols=still_missing or None)
            except Exception:
                pass
            finally:
                _LIVE_CRYPTO_FETCH_LOCK.release()

    with _LIVE_CRYPTO_LOCK:
        if wanted:
            out = {s: _LIVE_CRYPTO_CACHE[s]["price"] for s in wanted if s in _LIVE_CRYPTO_CACHE}
        else:
            out = {s: info["price"] for s, info in _LIVE_CRYPTO_CACHE.items()}
        return out, _LIVE_CRYPTO_AT, _LIVE_CRYPTO_SOURCE


def get_live_crypto_price(symbol: str, max_age_sec: float = 4.0) -> float | None:
    sym = (symbol or "").upper().strip()
    if not sym:
        return None
    prices, _, _ = get_live_crypto_prices([sym], max_age_sec=max_age_sec)
    return prices.get(sym)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


_LAST_TRUNCGIL_GOOD: dict[str, dict] = {}


def fetch_truncgil_gold() -> dict[str, dict]:
    """Türkiye serbest piyasa alış/satış altın ve gümüş fiyatlarını çeker (Truncgil v4)."""
    global _LAST_TRUNCGIL_GOOD
    url = "https://finans.truncgil.com/v4/today.json"
    headers = {**DEFAULT_HEADERS, "Connection": "close"}
    last_err = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8", errors="replace").strip()
            if not raw or not raw.startswith("{") or not raw.endswith("}"):
                raise ValueError("Eksik/yarım JSON yanıtı")
            data = json.loads(raw)
            if isinstance(data, dict) and data.get("Update_Date"):
                _LAST_TRUNCGIL_GOOD = data
                return data
        except Exception as exc:
            last_err = exc
            time.sleep(0.45 * (attempt + 1))
    if last_err:
        log_line(f"    Truncgil uyarısı: {last_err}", verbose=False)
    if _LAST_TRUNCGIL_GOOD:
        log_line("    Truncgil yedek önbelleği kullanılıyor.", verbose=False)
        return _LAST_TRUNCGIL_GOOD
    return {}


def log_line(msg: str, verbose: bool = True) -> None:
    if verbose and sys.stdout is not None:
        try:
            print(msg)
        except Exception:
            pass
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(os.path.join(DATA_DIR, "fetcher.log"), "a", encoding="utf-8") as lf:
            lf.write(f"{msg}\n")
    except Exception:
        pass


def export_daily_csv(run_date: str) -> str:
    """Günlük özet CSV dosyası (Excel ile Türkçe karakter uyumlu UTF-8-BOM)."""
    os.makedirs(DATA_DIR, exist_ok=True)
    csv_path = os.path.join(DATA_DIR, f"gunluk_ozet_{run_date}.csv")
    rows = query_assets(category="all", search="", sort_by="default", sort_dir="asc")

    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow([
            "Sembol", "Varlık Adı", "Ana Kategori", "Kategoriler",
            "Fiyat", "Para Birimi", "TRY Karşılığı", "Önceki Kapanış",
            "Günlük Değişim (%)", "Gün İçi Düşük", "Gün İçi Yüksek",
            "Hacim", "Kaynak", "Son Güncelleme"
        ])
        for r in rows:
            writer.writerow([
                r["symbol"],
                r["name"],
                r["primary_category"],
                ", ".join(r["categories"]),
                "" if r["price"] is None else f"{r['price']:.4f}",
                r["currency"],
                "" if r["price_try"] is None else f"{r['price_try']:.4f}",
                "" if r["prev_close"] is None else f"{r['prev_close']:.4f}",
                "" if r["change_pct"] is None else f"{r['change_pct']:.2f}",
                "" if r["day_low"] is None else f"{r['day_low']:.4f}",
                "" if r["day_high"] is None else f"{r['day_high']:.4f}",
                "" if r["volume"] is None else f"{r['volume']:.0f}",
                "Hesaplanan" if r["is_calculated"] else r["source"],
                r["updated_at"] or "",
            ])
    return csv_path


_USD_TRY_CACHE: tuple[float | None, float] = (None, 0.0)


def _get_cached_usd_try(max_age_sec: float = 60.0) -> float | None:
    global _USD_TRY_CACHE
    val, ts = _USD_TRY_CACHE
    now = time.time()
    if val and val > 0 and (now - ts) < max_age_sec:
        return val
    fresh = get_latest_price_value("USD/TRY")
    if fresh and float(fresh) > 0:
        _USD_TRY_CACHE = (float(fresh), now)
        return float(fresh)
    return val


def run_crypto_fast(verbose: bool = False) -> dict:
    """Yalnızca kripto paraları tek toplu istekle hızlı günceller (sparkline korunur)."""
    crypto_data, errors = fetch_crypto_prices(with_klines=False)
    usd_try = _get_cached_usd_try()
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    updated = 0
    if crypto_data:
        catalog_coins = {sym for sym, _n, _p, _a in COIN_LIST}
        bulk_items = []
        for sym, info in crypto_data.items():
            if sym not in catalog_coins:
                continue
            price = info["price"]
            price_try = price * usd_try if usd_try else None
            bulk_items.append({
                "symbol": sym,
                "price": price,
                "price_try": price_try,
                "prev_close": info.get("prev_close"),
                "day_high": info.get("day_high"),
                "day_low": info.get("day_low"),
                "volume": info.get("volume"),
                "currency": "USD",
            })
        if bulk_items:
            with get_conn() as conn:
                update_live_prices_bulk(conn, bulk_items, updated_at=now_iso)
            updated = len(bulk_items)
    if verbose:
        print(f"[{now_iso}] Hızlı coin güncellemesi: {updated}/{len(COIN_LIST)}")
    return {"finished_at": now_iso, "updated": updated, "total": len(COIN_LIST), "errors": errors[:5]}


def run_fetch(verbose: bool = True) -> dict:
    """Tüm piyasaların verilerini çeker, SQLite veritabanına ve günlük CSV'ye kaydeder."""
    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    log_line(f"[{started_at}] Piyasa verileri güncelleniyor...", verbose)

    init_db()
    catalog = build_catalog()
    sync_catalog(catalog)

    yahoo_assets = [a for a in catalog if a["source"] in ("yahoo", "yahoo_cross")]
    yahoo_cross_symbols = {a["symbol"] for a in catalog if a["source"] == "yahoo_cross"}
    yahoo_data: dict[str, dict] = {}
    errors: list[str] = []

    # 1) Kripto verileri (Binance)
    log_line(" -> Kripto paralar (Binance) çekiliyor...", verbose)
    crypto_data, crypto_errors = fetch_crypto_prices()
    errors.extend(crypto_errors)
    log_line(f"    {len(crypto_data)}/{len(COIN_LIST)} coin alındı.", verbose)

    # 2) Türkiye serbest piyasa altın/gümüş (Truncgil v4 - Harem Altın Turnstile nedeniyle alternatif)
    truncgil_data = fetch_truncgil_gold()
    if truncgil_data:
        log_line(" -> Altın & gümüş (Truncgil TR serbest piyasa) alındı.", verbose)
    else:
        log_line(" -> Truncgil erişilemedi, altın için spot ons + USD/TRY hesabı kullanılacak.", verbose)

    # 3) BIST, Döviz, Altın/Maden Ons, Endeksler, ABD hisseleri (paralel)
    log_line(f" -> {len(yahoo_assets)} Yahoo Finance varlığı çekiliyor...", verbose)
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {ex.submit(fetch_yahoo_asset, a): a["symbol"] for a in yahoo_assets}
        for fut in as_completed(fut_map):
            sym, payload, err = fut.result()
            if payload is not None:
                yahoo_data[sym] = payload
            else:
                errors.append(f"{sym}: {err}")
    log_line(f"    {len(yahoo_data)}/{len(yahoo_assets)} varlık alındı.", verbose)

    # USD/TRY, EUR/TRY, GBP/TRY, CHF/TRY ve diğer para birimi kurları (yabancı hisse & coin TRY dönüşümü için)
    usd_try_info = yahoo_data.get("USD/TRY")
    usd_try = usd_try_info["price"] if usd_try_info else None
    usd_try_prev = usd_try_info["prev_close"] if usd_try_info else None
    def _fx_try(pair_sym: str) -> float | None:
        info = yahoo_data.get(pair_sym)
        if not info or not info.get("price"):
            return None
        if pair_sym in yahoo_cross_symbols:
            return (usd_try / info["price"]) if usd_try else None
        return info["price"]

    fx_rates_try = {
        "TRY": 1.0,
        "USD": usd_try,
        "EUR": _fx_try("EUR/TRY"),
        "GBP": _fx_try("GBP/TRY"),
        "CHF": _fx_try("CHF/TRY"),
        "JPY": _fx_try("JPY/TRY"),
        "AUD": _fx_try("AUD/TRY"),
        "CAD": _fx_try("CAD/TRY"),
        "AED": _fx_try("AED/TRY"),
    }
    # DKK (Novo Nordisk) ve KRW (Samsung) TRY dönüşümü
    if isinstance(truncgil_data.get("DKK"), dict) and truncgil_data["DKK"].get("Selling"):
        fx_rates_try["DKK"] = float(truncgil_data["DKK"]["Selling"])
    elif usd_try:
        try:
            dkk_r = http_get_json("https://query1.finance.yahoo.com/v8/finance/chart/DKK=X?interval=1d&range=5d", timeout=6)
            dkk_p = ((dkk_r.get("chart") or {}).get("result") or [{}])[0].get("meta", {}).get("regularMarketPrice")
            if dkk_p and float(dkk_p) > 0:
                fx_rates_try["DKK"] = usd_try / float(dkk_p)
        except Exception:
            pass
    if usd_try:
        try:
            krw_r = http_get_json("https://query1.finance.yahoo.com/v8/finance/chart/KRW=X?interval=1d&range=5d", timeout=6)
            krw_p = ((krw_r.get("chart") or {}).get("result") or [{}])[0].get("meta", {}).get("regularMarketPrice")
            if krw_p and float(krw_p) > 0:
                fx_rates_try["KRW"] = usd_try / float(krw_p)
        except Exception:
            pass

    usd_try_by_date: dict[str, float] = {}
    if usd_try_info and usd_try_info.get("sparkline"):
        for pt in usd_try_info["sparkline"]:
            usd_try_by_date[pt["date"]] = pt["value"]

    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    saved_count = 0

    with get_conn() as conn:
        # Yahoo verilerini kaydet (çapraz döviz kurlarını Truncgil öncelikli + USD/TRY yedekli hesapla)
        for sym, info in yahoo_data.items():
            if sym in yahoo_cross_symbols:
                if not usd_try or not info["price"]:
                    continue
                cross_spark = []
                for pt in info.get("sparkline") or []:
                    d = pt["date"]
                    if pt["value"]:
                        fx_d = usd_try_by_date.get(d, usd_try)
                        cross_spark.append({"date": d, "value": fx_d / pt["value"]})

                # Yahoo'nun SAR=X / CNY=X önceki kapanışları bazen hatalı olduğundan
                # Truncgil v4 canlı kur ve değişim yüzdesi mevcutsa onu önceliklendir.
                base_ccy = sym.split("/")[0].upper()
                t_fx = truncgil_data.get(base_ccy) if (truncgil_data and base_ccy in ("SAR", "CNY", "NOK", "SEK")) else None
                if isinstance(t_fx, dict) and t_fx.get("Selling"):
                    cross_price = float(t_fx["Selling"])
                    cross_low = float(t_fx.get("Buying") or cross_price)
                    cross_high = cross_price
                    cross_prev = None
                    if t_fx.get("Change") is not None:
                        try:
                            c_f = float(t_fx["Change"])
                            if c_f > -100:
                                cross_prev = cross_price / (1.0 + (c_f / 100.0))
                        except (TypeError, ValueError):
                            cross_prev = None
                    is_calc = False
                else:
                    cross_price = usd_try / info["price"]
                    cross_prev = (usd_try_prev / info["prev_close"]) if (usd_try_prev and info.get("prev_close")) else None
                    cross_high = (usd_try / info["day_low"]) if info.get("day_low") else None
                    cross_low = (usd_try / info["day_high"]) if info.get("day_high") else None
                    is_calc = True

                upsert_price(
                    conn=conn,
                    symbol=sym,
                    price=cross_price,
                    price_try=cross_price,
                    prev_close=cross_prev,
                    day_high=cross_high,
                    day_low=cross_low,
                    volume=None,
                    currency="TRY",
                    sparkline=cross_spark,
                    is_calculated=is_calc,
                    updated_at=now_iso,
                )
                saved_count += 1
                continue

            price = info["price"]
            curr = info["currency"]
            price_try = None
            rate = fx_rates_try.get(curr)
            if rate:
                price_try = price * rate

            upsert_price(
                conn=conn,
                symbol=sym,
                price=price,
                price_try=price_try,
                prev_close=info.get("prev_close"),
                day_high=info.get("day_high"),
                day_low=info.get("day_low"),
                volume=info.get("volume"),
                currency=curr,
                sparkline=info.get("sparkline"),
                is_calculated=False,
                updated_at=now_iso,
            )
            saved_count += 1

        # Kripto verilerini kaydet (+ dinamik keşfedilen coinleri assets tablosuna ekle!)
        curated_coin_set = {sym for sym, _name, _pair, _aliases in COIN_LIST}
        dyn_asset_rows = []
        for sym, info in crypto_data.items():
            if sym not in curated_coin_set:
                dyn_asset_rows.append((
                    sym,
                    f"{sym} (Binance)",
                    json.dumps(["coin"], ensure_ascii=False),
                    "coin",
                    "binance",
                    f"{sym}USDT",
                    "USD",
                    f"{sym.lower()} usdt coin kripto binance",
                    normalize_tr(f"{sym} {sym} usdt coin kripto binance"),
                ))
        if dyn_asset_rows:
            conn.executemany(
                """
                INSERT INTO assets (
                    symbol, name, categories, primary_category,
                    source, source_symbol, currency, aliases, search_text
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol) DO NOTHING
                """,
                dyn_asset_rows,
            )
        for sym, info in crypto_data.items():
            price = info["price"]
            price_try = price * usd_try if usd_try else None
            upsert_price(
                conn=conn,
                symbol=sym,
                price=price,
                price_try=price_try,
                prev_close=info.get("prev_close"),
                day_high=info.get("day_high"),
                day_low=info.get("day_low"),
                volume=info.get("volume"),
                currency="USD",
                sparkline=info.get("sparkline"),
                is_calculated=False,
                updated_at=now_iso,
            )
            saved_count += 1

        # Yerel altın ve gümüş çeşitleri (öncelik Truncgil TR serbest piyasa alış/satış, yedek spot hesap)
        for sym, _name, base_sym, factor, _aliases, truncgil_key in DERIVED_METALS:
            base_info = yahoo_data.get(base_sym)
            derived_spark = []
            if base_info and usd_try:
                for pt in base_info.get("sparkline") or []:
                    d = pt["date"]
                    fx_d = usd_try_by_date.get(d, usd_try)
                    derived_spark.append({
                        "date": d,
                        "value": ((pt["value"] * fx_d) / TROY_OUNCE_GRAMS) * factor,
                    })

            t_entry = truncgil_data.get(truncgil_key) if (truncgil_data and truncgil_key) else None
            if isinstance(t_entry, dict) and t_entry.get("Selling"):
                sell_price = float(t_entry["Selling"])
                buy_price = float(t_entry.get("Buying") or sell_price)
                chg_pct = t_entry.get("Change")
                prev_val = None
                if chg_pct is not None:
                    try:
                        c_f = float(chg_pct)
                        if c_f > -100:
                            prev_val = sell_price / (1.0 + (c_f / 100.0))
                    except (TypeError, ValueError):
                        prev_val = None

                upsert_price(
                    conn=conn,
                    symbol=sym,
                    price=sell_price,
                    price_try=sell_price,
                    prev_close=prev_val,
                    day_high=sell_price,
                    day_low=buy_price,
                    volume=None,
                    currency="TRY",
                    sparkline=derived_spark,
                    is_calculated=False,
                    updated_at=now_iso,
                )
                saved_count += 1
            elif usd_try and base_info:
                gram_try = (base_info["price"] * usd_try) / TROY_OUNCE_GRAMS
                price_val = gram_try * factor

                prev_val = None
                if base_info.get("prev_close") and usd_try_prev:
                    prev_gram_try = (base_info["prev_close"] * usd_try_prev) / TROY_OUNCE_GRAMS
                    prev_val = prev_gram_try * factor

                high_val = ((base_info["day_high"] * usd_try) / TROY_OUNCE_GRAMS) * factor if base_info.get("day_high") else None
                low_val = ((base_info["day_low"] * usd_try) / TROY_OUNCE_GRAMS) * factor if base_info.get("day_low") else None

                upsert_price(
                    conn=conn,
                    symbol=sym,
                    price=price_val,
                    price_try=price_val,
                    prev_close=prev_val,
                    day_high=high_val,
                    day_low=low_val,
                    volume=None,
                    currency="TRY",
                    sparkline=derived_spark,
                    is_calculated=True,
                    updated_at=now_iso,
                )
                saved_count += 1

        total_expected = len(catalog) + len(dyn_asset_rows)
        failed_count = max(0, total_expected - saved_count)
        finished_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        status = "ok" if failed_count == 0 else ("partial" if saved_count > 0 else "failed")
        notes = "; ".join(errors[:10]) if errors else "Tüm veriler başarıyla güncellendi."

        conn.execute(
            """
            INSERT INTO fetch_runs (
                started_at, finished_at, total_assets, succeeded, failed, status, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (started_at, finished_at, total_expected, saved_count, failed_count, status, notes),
        )

    csv_path = export_daily_csv(finished_at[:10])
    summary = {
        "started_at": started_at,
        "finished_at": finished_at,
        "total": total_expected,
        "succeeded": saved_count,
        "failed": failed_count,
        "status": "ok" if total_expected == saved_count else ("partial" if saved_count > 0 else "failed"),
        "usd_try": usd_try,
        "csv_path": csv_path,
        "errors_sample": errors[:10],
    }

    log_line(f"[{finished_at}] Tamamlandı: {saved_count}/{len(catalog)} varlık kaydedildi.", verbose)
    log_line(f" -> CSV özeti: {csv_path}", verbose)
    if errors:
        log_line(f" -> Uyarı ({len(errors)} adet). İlk birkaç tanesi: {errors[:5]}", verbose)

    return summary


if __name__ == "__main__":
    # Windows konsollarında Türkçe karakter sorunu olmasın; pythonw ile çalışırken stdout None olur
    if sys.stdout is not None:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    run_fetch(verbose=(sys.stdout is not None))
