# -*- coding: utf-8 -*-
"""
Günlük Teknik Analiz Motoru (Sabah Analizi)
Tüm varlıklar (BIST 30, BIST 100, Coin, Altın, Döviz, ABD Hisseleri, Endeksler) için
90 günlük OHLC mum verileri üzerinden teknik göstergeler ve matematiksel
destek / direnç / risk referans seviyeleri üretir.

NOT: Çıktılar yalnızca teknik gösterge tabanlı bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import csv
import json
import math
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from alarms import push_custom_alert
from assets import COIN_LIST, DERIVED_METALS, build_catalog
from db import (
    DATA_DIR,
    get_conn,
    get_latest_price_value,
    get_ohlc_history,
    init_db,
    record_coin_opportunity_alert,
    sync_catalog,
    upsert_analysis,
    upsert_ohlc_rows,
)
from fetcher import DEFAULT_HEADERS, TROY_OUNCE_GRAMS, binance_get_json, log_line

_MKT_OPP_LOCK = threading.Lock()
_MKT_OPP_LAST_SENT: dict[str, tuple[float, float]] = {}
_MKT_OPP_COOLDOWN_SEC = 4 * 3600.0
_CAT_LABELS_TR = {
    "bist": "BIST",
    "yabanci": "Yabancı Hisse",
    "altin": "Altın",
    "doviz": "Döviz",
    "endeks": "Endeks",
}


def _http_json(url: str, timeout: int = 12):
    req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def fetch_yahoo_ohlc(source_symbol: str, range_str: str = "3mo") -> list[dict]:
    valid_ranges = {"1mo", "3mo", "6mo", "1y", "2y"}
    rng = range_str if range_str in valid_ranges else "3mo"
    ticker = urllib.parse.quote(source_symbol, safe="")
    urls = [
        f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d&range={rng}",
        f"https://query2.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d&range={rng}",
    ]
    for url in urls:
        try:
            data = _http_json(url, timeout=12)
            res = (data.get("chart") or {}).get("result") or []
            if not res:
                continue
            r0 = res[0]
            meta_ccy = str((r0.get("meta") or {}).get("currency") or "").strip()
            price_scale = 0.01 if meta_ccy in ("GBp", "GBX") else 1.0
            ts_list = r0.get("timestamp") or []
            q = ((r0.get("indicators") or {}).get("quote") or [{}])[0]
            opens = q.get("open") or []
            highs = q.get("high") or []
            lows = q.get("low") or []
            closes = q.get("close") or []
            vols = q.get("volume") or []
            out = []
            for i, ts in enumerate(ts_list):
                cl = closes[i] if i < len(closes) else None
                if cl is None or cl <= 0:
                    continue
                op = opens[i] if i < len(opens) and opens[i] is not None else cl
                hi = highs[i] if i < len(highs) and highs[i] is not None else max(op, cl)
                lo = lows[i] if i < len(lows) and lows[i] is not None else min(op, cl)
                vol = vols[i] if i < len(vols) and vols[i] is not None else 0.0
                dt = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
                out.append({
                    "date": dt,
                    "open": float(op) * price_scale,
                    "high": float(hi) * price_scale,
                    "low": float(lo) * price_scale,
                    "close": float(cl) * price_scale,
                    "volume": float(vol or 0.0),
                })
            # Aynı gün tekrar eden satırları sonuncusuyla tekilleştir
            dedup = {}
            for c in out:
                dedup[c["date"]] = c
            return [dedup[k] for k in sorted(dedup.keys())]
        except Exception:
            continue
    return []


def fetch_binance_ohlc(pair: str, limit: int = 90) -> list[dict]:
    lim = max(10, min(500, int(limit)))
    try:
        rows = binance_get_json(f"/api/v3/klines?symbol={pair}&interval=1d&limit={lim}", timeout=12)
        out = []
        for row in rows:
            ts_ms = int(row[0])
            dt = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d")
            out.append({
                "date": dt,
                "open": float(row[1]),
                "high": float(row[2]),
                "low": float(row[3]),
                "close": float(row[4]),
                "volume": float(row[7]),
            })
        return out
    except Exception:
        return []


def sma(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    return sum(values[-period:]) / period


def ema(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    k = 2.0 / (period + 1.0)
    e = sum(values[:period]) / period
    for v in values[period:]:
        e = v * k + e * (1.0 - k)
    return e


def rsi(values: list[float], period: int = 14) -> float | None:
    if len(values) < period + 1:
        return None
    gains = []
    losses = []
    for i in range(1, len(values)):
        diff = values[i] - values[i - 1]
        gains.append(max(0.0, diff))
        losses.append(max(0.0, -diff))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def bollinger(values: list[float], period: int = 20, num_std: float = 2.0) -> tuple[float | None, float | None]:
    if len(values) < period:
        return None, None
    window = values[-period:]
    mean = sum(window) / period
    var = sum((x - mean) ** 2 for x in window) / period
    sd = math.sqrt(var)
    return mean - num_std * sd, mean + num_std * sd


def atr(candles: list[dict], period: int = 14) -> float | None:
    if len(candles) < period + 1:
        return None
    trs = []
    for i in range(1, len(candles)):
        h = candles[i]["high"]
        l = candles[i]["low"]
        pc = candles[i - 1]["close"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    a = sum(trs[:period]) / period
    for tr in trs[period:]:
        a = (a * (period - 1) + tr) / period
    return a


def _fmt_num(val: float | None, currency: str) -> str:
    if val is None:
        return "—"
    if val < 0.01:
        return f"{val:.6f}"
    if val < 1:
        return f"{val:.4f}"
    s = f"{val:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    if currency == "TRY":
        return f"{s} ₺"
    if currency == "USD":
        return f"${s}"
    return s


def compute_asset_analysis(asset: dict, candles: list[dict], analysis_date: str) -> dict | None:
    if not candles or len(candles) < 10:
        return None

    closes = [c["close"] for c in candles]
    highs = [c["high"] for c in candles]
    lows = [c["low"] for c in candles]
    price = closes[-1]
    curr = asset["currency"]

    sma20 = sma(closes, 20)
    sma50 = sma(closes, 50)
    ema12 = ema(closes, 12)
    ema26 = ema(closes, 26)
    rsi14 = rsi(closes, 14)
    bb_low, bb_up = bollinger(closes, 20, 2.0)
    atr14 = atr(candles, 14)

    # Son 20 ve 60 günlük dip-tepe ve klasik pivot
    look20_low = min(lows[-20:]) if len(lows) >= 20 else min(lows)
    look20_high = max(highs[-20:]) if len(highs) >= 20 else max(highs)
    prev_h, prev_l, prev_c = candles[-2]["high"], candles[-2]["low"], candles[-2]["close"]
    pivot = (prev_h + prev_l + prev_c) / 3.0
    piv_s1 = 2.0 * pivot - prev_h
    piv_r1 = 2.0 * pivot - prev_l

    eff_atr = atr14 if (atr14 and atr14 > 0) else max(price * 0.025, 1e-8)

    # Destek (alım izleme) bölgesi: güncel fiyatın altındaki mantıklı seviyelerin birleşimi
    sup_candidates = [x for x in (look20_low, bb_low, sma20 if (sma20 and sma20 < price) else None, sma50 if (sma50 and sma50 < price) else None, piv_s1 if piv_s1 < price else None) if x is not None and x > 0 and x < price * 1.005]
    if sup_candidates:
        sup_candidates.sort(reverse=True)
        nearest_sup = sup_candidates[0]
        # Fiyatın çok dibindeyse ATR ile bant oluştur
        if nearest_sup > price * 0.992:
            nearest_sup = max(look20_low, price - 0.8 * eff_atr)
    else:
        nearest_sup = max(price - 1.2 * eff_atr, price * 0.92)

    support_low = max(0.0, nearest_sup - 0.35 * eff_atr)
    support_high = min(price * 0.998, nearest_sup + 0.25 * eff_atr) if nearest_sup < price else nearest_sup
    if support_low > support_high:
        support_low, support_high = support_high * 0.985, support_high

    # Direnç (satım izleme) bölgesi: güncel fiyatın üstündeki seviyeler
    res_candidates = [x for x in (look20_high, bb_up, sma20 if (sma20 and sma20 > price) else None, sma50 if (sma50 and sma50 > price) else None, piv_r1 if piv_r1 > price else None) if x is not None and x > price * 1.005]
    if res_candidates:
        res_candidates.sort()
        nearest_res = res_candidates[0]
        if nearest_res < price * 1.015 and len(res_candidates) > 1:
            nearest_res = res_candidates[1]
    else:
        nearest_res = price + 1.8 * eff_atr

    resistance_low = max(price * 1.005, nearest_res - 0.25 * eff_atr)
    resistance_high = max(resistance_low * 1.008, nearest_res + 0.45 * eff_atr)

    # Stop referans (destek altı güvenlik mesafesi)
    stop_ref = max(0.0, support_low - 0.9 * eff_atr)

    # Risk / Ödül oranı (güncel fiyattan destek ortası - direnç ortası)
    entry_mid = (support_low + support_high) / 2.0
    target_mid = (resistance_low + resistance_high) / 2.0
    risk = max(entry_mid - stop_ref, price * 0.005)
    reward = max(0.0, target_mid - entry_mid)
    rr_ratio = round(reward / risk, 2) if risk > 0 else None

    # Teknik skor (0-100)
    score = 50.0
    if sma20 is not None:
        score += 10.0 if price >= sma20 else -10.0
    if sma50 is not None:
        score += 10.0 if price >= sma50 else -10.0
    if ema12 is not None and ema26 is not None:
        score += 8.0 if ema12 >= ema26 else -8.0
    if rsi14 is not None:
        if rsi14 < 32:
            score += 14.0  # Aşırı satım tepki potansiyeli
        elif 40 <= rsi14 <= 60:
            score += 6.0
        elif rsi14 > 72:
            score -= 14.0  # Aşırı alım ısınma riski
        elif rsi14 > 65:
            score -= 5.0
    if bb_low is not None and price <= bb_low * 1.015:
        score += 8.0
    if bb_up is not None and price >= bb_up * 0.99:
        score -= 8.0
    score = max(5.0, min(95.0, round(score, 1)))

    # Sinyal etiketi
    if rsi14 is not None and rsi14 <= 34:
        signal = "Alım Bölgesi (Tepki)"
        signal_key = "buy_watch"
    elif rsi14 is not None and rsi14 >= 72:
        signal = "Direnç / Dikkat"
        signal_key = "caution"
    elif score >= 68:
        signal = "Güçlü Pozitif"
        signal_key = "buy_watch"
    elif score >= 56:
        signal = "Pozitif Eğilim"
        signal_key = "positive"
    elif score <= 38:
        signal = "Zayıf / Temkinli"
        signal_key = "caution"
    else:
        signal = "Nötr / Yatay"
        signal_key = "neutral"

    # Kısa Türkçe yorum
    parts = []
    if rsi14 is not None:
        if rsi14 < 35:
            parts.append(f"RSI {rsi14:.1f} ile aşırı satım yakınında (tepki izlenebilir).")
        elif rsi14 > 70:
            parts.append(f"RSI {rsi14:.1f} ile aşırı alım bölgesinde (kâr realizasyonu riski).")
        else:
            parts.append(f"RSI {rsi14:.1f} (dengeli).")
    if sma20 is not None:
        pos20 = "üzerinde" if price >= sma20 else "altında"
        parts.append(f"Fiyat 20g ortalamanın ({_fmt_num(sma20, curr)}) {pos20}.")
    parts.append(f"Destek/alım bandı: {_fmt_num(support_low, curr)}–{_fmt_num(support_high, curr)}, direnç/satım bandı: {_fmt_num(resistance_low, curr)}–{_fmt_num(resistance_high, curr)}.")

    return {
        "symbol": asset["symbol"],
        "analysis_date": analysis_date,
        "price": price,
        "currency": curr,
        "score": score,
        "signal": signal,
        "signal_key": signal_key,
        "rsi14": round(rsi14, 2) if rsi14 is not None else None,
        "sma20": sma20,
        "sma50": sma50,
        "ema12": ema12,
        "ema26": ema26,
        "bb_lower": bb_low,
        "bb_upper": bb_up,
        "atr14": atr14,
        "support_low": support_low,
        "support_high": support_high,
        "resistance_low": resistance_low,
        "resistance_high": resistance_high,
        "stop_ref": stop_ref,
        "rr_ratio": rr_ratio,
        "summary_tr": " ".join(parts),
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    }


def fetch_chart_candles(symbol: str, range_str: str = "3mo") -> list[dict]:
    """Grafik Stüdyosu için seçili aralıkta OHLC mumlarını döndürür."""
    catalog = {a["symbol"]: a for a in build_catalog()}
    asset = catalog.get(symbol.upper())
    if not asset:
        return get_ohlc_history(symbol, limit=180)

    range_to_limit = {"1mo": 32, "3mo": 92, "6mo": 185, "1y": 365, "2y": 500}
    lim = range_to_limit.get(range_str, 92)

    if asset["source"] == "binance":
        candles = fetch_binance_ohlc(asset["source_symbol"], limit=lim)
        if candles:
            return candles
    elif asset["source"] == "yahoo":
        candles = fetch_yahoo_ohlc(asset["source_symbol"], range_str=range_str)
        if candles:
            return candles
    elif asset["source"] == "yahoo_cross":
        fx_candles = fetch_yahoo_ohlc("USDTRY=X", range_str=range_str)
        cross_candles = fetch_yahoo_ohlc(asset["source_symbol"], range_str=range_str)
        if fx_candles and cross_candles:
            fx_map = {c["date"]: c["close"] for c in fx_candles}
            last_fx = fx_candles[-1]["close"]
            out = []
            for c in cross_candles:
                fx = fx_map.get(c["date"], last_fx)
                if c["close"] > 0:
                    out.append({
                        "date": c["date"],
                        "open": fx / c["open"] if c["open"] > 0 else fx / c["close"],
                        "high": fx / c["low"] if c["low"] > 0 else fx / c["close"],
                        "low": fx / c["high"] if c["high"] > 0 else fx / c["close"],
                        "close": fx / c["close"],
                        "volume": 0.0,
                    })
            return out
    elif asset["source"] == "truncgil":
        # Altın/gümüş mum geçmişi için spot ons + USD/TRY geçmişini ölçekle
        meta_map = {sym: (base_sym, factor) for sym, _n, base_sym, factor, _a, _tk in DERIVED_METALS}
        if asset["symbol"] in meta_map:
            base_sym, factor = meta_map[asset["symbol"]]
            base_ticker = "GC=F" if base_sym == "XAU/USD" else "SI=F"
            fx_candles = fetch_yahoo_ohlc("USDTRY=X", range_str=range_str)
            metal_candles = fetch_yahoo_ohlc(base_ticker, range_str=range_str)
            if fx_candles and metal_candles:
                fx_map = {c["date"]: c["close"] for c in fx_candles}
                last_fx = fx_candles[-1]["close"]
                out = []
                for c in metal_candles:
                    fx = fx_map.get(c["date"], last_fx)
                    mult = (fx / TROY_OUNCE_GRAMS) * factor
                    out.append({
                        "date": c["date"],
                        "open": c["open"] * mult,
                        "high": c["high"] * mult,
                        "low": c["low"] * mult,
                        "close": c["close"] * mult,
                        "volume": 0.0,
                    })
                # Güncel Truncgil kapanışı varsa son muma yansıt
                live_p = get_latest_price_value(asset["symbol"])
                if live_p and out:
                    out[-1]["close"] = live_p
                    out[-1]["high"] = max(out[-1]["high"], live_p)
                    out[-1]["low"] = min(out[-1]["low"], live_p)
                return out

    return get_ohlc_history(symbol, limit=lim)


def export_analysis_csv(analysis_date: str, rows: list[dict], name_map: dict[str, tuple[str, str]]) -> str:
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, f"sabah_analizi_{analysis_date}.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow([
            "Sembol", "Varlık", "Kategori", "Fiyat", "Para Birimi",
            "Skor", "Sinyal", "RSI(14)", "SMA20", "SMA50",
            "Destek/Alım Alt", "Destek/Alım Üst",
            "Direnç/Satım Alt", "Direnç/Satım Üst",
            "Stop Referans", "Risk/Ödül", "Teknik Özet",
        ])
        for r in rows:
            nm, cat = name_map.get(r["symbol"], ("", ""))
            w.writerow([
                r["symbol"], nm, cat, f"{r['price']:.4f}", r["currency"],
                r["score"], r["signal"],
                "" if r["rsi14"] is None else f"{r['rsi14']:.2f}",
                "" if r["sma20"] is None else f"{r['sma20']:.4f}",
                "" if r["sma50"] is None else f"{r['sma50']:.4f}",
                f"{r['support_low']:.4f}", f"{r['support_high']:.4f}",
                f"{r['resistance_low']:.4f}", f"{r['resistance_high']:.4f}",
                f"{r['stop_ref']:.4f}",
                "" if r["rr_ratio"] is None else f"{r['rr_ratio']:.2f}",
                r["summary_tr"],
            ])
    return path


def run_daily_analysis(verbose: bool = True) -> dict:
    """Tüm 182 varlığı tarar, 90 günlük OHLC geçmişini günceller ve günlük teknik analiz üretir."""
    started = datetime.now(timezone.utc).astimezone()
    analysis_date = started.strftime("%Y-%m-%d")
    log_line(f"[{started.isoformat(timespec='seconds')}] Sabah teknik analizi başlatıldı ({analysis_date})...", verbose)

    init_db()
    catalog = build_catalog()
    sync_catalog(catalog)

    # Önce USD/TRY ve ons altın/gümüş 3mo verisini çek (türetilmiş & çapraz varlıklar için)
    fx_candles = fetch_yahoo_ohlc("USDTRY=X", range_str="3mo")
    fx_map = {c["date"]: c["close"] for c in fx_candles}
    last_fx = fx_candles[-1]["close"] if fx_candles else (get_latest_price_value("USD/TRY") or 0.0)

    xau_candles = fetch_yahoo_ohlc("GC=F", range_str="3mo")
    xag_candles = fetch_yahoo_ohlc("SI=F", range_str="3mo")

    candle_store: dict[str, list[dict]] = {}
    if fx_candles:
        candle_store["USD/TRY"] = fx_candles
    if xau_candles:
        candle_store["XAU/USD"] = xau_candles
    if xag_candles:
        candle_store["XAG/USD"] = xag_candles

    def _fetch_one(asset: dict) -> tuple[str, list[dict]]:
        sym = asset["symbol"]
        if sym in candle_store:
            return sym, candle_store[sym]
        if asset["source"] == "binance":
            return sym, fetch_binance_ohlc(asset["source_symbol"], limit=90)
        if asset["source"] in ("yahoo", "yahoo_cross"):
            return sym, fetch_yahoo_ohlc(asset["source_symbol"], range_str="3mo")
        return sym, []

    direct_assets = [a for a in catalog if a["source"] in ("binance", "yahoo", "yahoo_cross")]
    log_line(f" -> {len(direct_assets)} varlık için 90 günlük mum verileri alınıyor...", verbose)

    raw_results: dict[str, list[dict]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(_fetch_one, a) for a in direct_assets]
        for f in as_completed(futs):
            sym, cdl = f.result()
            if cdl:
                raw_results[sym] = cdl

    # Çapraz kurlar ve yerel altın/gümüş mumlarını hesapla
    for a in catalog:
        sym = a["symbol"]
        if a["source"] == "yahoo_cross" and sym in raw_results and last_fx:
            out = []
            for c in raw_results[sym]:
                fx = fx_map.get(c["date"], last_fx)
                if c["close"] > 0:
                    out.append({
                        "date": c["date"],
                        "open": fx / c["open"] if c["open"] > 0 else fx / c["close"],
                        "high": fx / c["low"] if c["low"] > 0 else fx / c["close"],
                        "low": fx / c["high"] if c["high"] > 0 else fx / c["close"],
                        "close": fx / c["close"],
                        "volume": 0.0,
                    })
            candle_store[sym] = out
        elif sym in raw_results:
            candle_store[sym] = raw_results[sym]

    metal_meta = {sym: (base_sym, factor) for sym, _n, base_sym, factor, _a, _tk in DERIVED_METALS}
    for sym, (base_sym, factor) in metal_meta.items():
        base_cdl = xau_candles if base_sym == "XAU/USD" else xag_candles
        if not base_cdl or not last_fx:
            continue
        out = []
        for c in base_cdl:
            fx = fx_map.get(c["date"], last_fx)
            mult = (fx / TROY_OUNCE_GRAMS) * factor
            out.append({
                "date": c["date"],
                "open": c["open"] * mult,
                "high": c["high"] * mult,
                "low": c["low"] * mult,
                "close": c["close"] * mult,
                "volume": 0.0,
            })
        live_p = get_latest_price_value(sym)
        if live_p and out:
            out[-1]["close"] = live_p
            out[-1]["high"] = max(out[-1]["high"], live_p)
            out[-1]["low"] = min(out[-1]["low"], live_p)
        candle_store[sym] = out

    # Analizleri hesapla ve SQLite'a kaydet
    saved_rows = []
    name_map = {a["symbol"]: (a["name"], a["primary_category"]) for a in catalog}

    with get_conn() as conn:
        for a in catalog:
            sym = a["symbol"]
            cdl = candle_store.get(sym) or get_ohlc_history(sym, limit=90)
            if cdl:
                upsert_ohlc_rows(conn, sym, cdl, a["currency"])
            analysis = compute_asset_analysis(a, cdl, analysis_date)
            if analysis:
                upsert_analysis(conn, analysis)
                saved_rows.append(analysis)

    csv_path = export_analysis_csv(analysis_date, saved_rows, name_map)
    opp_sent = []
    try:
        opp_sent = emit_market_opportunity_alerts(saved_rows, name_map, max_alerts=3)
    except Exception:
        pass
    finished = datetime.now(timezone.utc).astimezone()
    log_line(
        f"[{finished.isoformat(timespec='seconds')}] Sabah analizi tamamlandı: "
        f"{len(saved_rows)}/{len(catalog)} varlık analiz edildi · {len(opp_sent)} yeni piyasa fırsatı bildirildi. CSV: {csv_path}",
        verbose,
    )
    return {
        "analysis_date": analysis_date,
        "total": len(catalog),
        "analyzed": len(saved_rows),
        "opportunity_alerts": len(opp_sent),
        "csv_path": csv_path,
        "finished_at": finished.isoformat(timespec="seconds"),
    }


def _fmt_alert_px(val: float, currency: str) -> str:
    c = str(currency or "TRY").upper()
    v = float(val or 0.0)
    if c == "TRY":
        return f"{v:,.4g} ₺" if v < 1 else f"{v:,.2f} ₺"
    sym = "$" if c == "USD" else ("€" if c == "EUR" else ("£" if c == "GBP" else f"{c} "))
    return f"{sym}{v:,.4f}" if v < 10 else f"{sym}{v:,.2f}"


def emit_market_opportunity_alerts(saved_rows: list[dict], name_map: dict[str, tuple[str, str]], max_alerts: int = 3) -> list[dict]:
    """BIST, Yabancı Hisse, Altın ve Döviz tarafında yüksek skorlu yeni ALINIR fırsatlarını bildirir."""
    cands = []
    for row in saved_rows or []:
        sym = str(row.get("symbol") or "").upper().strip()
        if not sym:
            continue
        nm, raw_cat = name_map.get(sym, (sym, ""))
        cat = str(raw_cat or "").lower()
        if cat.startswith("yb_"):
            cat = "yabanci"
        curr = str(row.get("currency") or "TRY").upper()
        if cat == "coin" or curr == "PTS":
            continue
        price = float(row.get("price") or 0.0)
        sc = float(row.get("score") or 0.0)
        rsi = row.get("rsi14")
        sma20 = row.get("sma20")
        if price <= 0 or sc < 68.0:
            continue
        if rsi is not None and float(rsi) >= 66.0:
            continue
        if sma20 is not None and float(sma20) > 0 and price < float(sma20) * 0.992:
            continue
        cands.append((row, nm, cat, curr))

    cands.sort(key=lambda x: float(x[0].get("score") or 0.0), reverse=True)
    now_ts = time.time()
    sent: list[dict] = []

    with _MKT_OPP_LOCK:
        fresh = []
        for row, nm, cat, curr in cands:
            sym = str(row["symbol"]).upper().strip()
            sc = float(row.get("score") or 0.0)
            prev = _MKT_OPP_LAST_SENT.get(sym)
            if prev:
                last_ts, last_sc = prev
                if (now_ts - last_ts) < _MKT_OPP_COOLDOWN_SEC and (sc - last_sc) < 6.0:
                    continue
            _MKT_OPP_LAST_SENT[sym] = (now_ts, sc)
            fresh.append((row, nm, cat, curr))
            if len(fresh) >= max_alerts:
                break

    for row, nm, cat, curr in fresh:
        sym = str(row["symbol"]).upper().strip()
        pr = float(row.get("price") or 0.0)
        tp = row.get("resistance_high") or row.get("resistance_low")
        sl = row.get("stop_ref")
        sc = float(row.get("score") or 0.0)
        rsi = row.get("rsi14")
        rsn = str(row.get("summary_tr") or row.get("signal") or "Teknik alım bölgesi")
        try:
            record_coin_opportunity_alert(
                symbol=sym,
                name=nm or sym,
                timeframe="1d",
                price=pr,
                target_price=float(tp) if tp else None,
                stop_price=float(sl) if sl else None,
                score=sc,
                rsi14=float(rsi) if rsi is not None else None,
                reasons=rsn,
                kind="opportunity",
                currency=curr,
                category=cat or "bist",
            )
        except Exception:
            pass
        cat_lbl = _CAT_LABELS_TR.get(cat, "Piyasa")
        pr_txt = _fmt_alert_px(pr, curr)
        upside_txt = f" → Hedef {_fmt_alert_px(float(tp), curr)}" if (tp and float(tp) > pr > 0) else ""
        ev = push_custom_alert(
            title=f"Alınabilir {cat_lbl} Fırsatı: {sym} (1G)",
            message=f"Skor {sc:.0f} · {pr_txt}{upside_txt} · {rsn[:90]}",
            symbol=sym,
            price=pr,
            kind="opportunity",
            meta={
                "timeframe": "1d",
                "category": cat,
                "currency": curr,
                "score": sc,
                "target_price": tp,
                "stop_price": sl,
                "rsi14": rsi,
                "reasons": rsn,
            },
            send_external=True,
        )
        sent.append(ev)
    return sent


if __name__ == "__main__":
    if sys.stdout is not None:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    run_daily_analysis(verbose=(sys.stdout is not None))

