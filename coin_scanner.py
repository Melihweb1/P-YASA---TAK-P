# -*- coding: utf-8 -*-
"""
Otomatik 4 Saatlik (4H) Kripto İndikatör Tarayıcısı.
Tüm 40 Binance coinini günde birkaç kez tarar;
EMA 20, Supertrend (10,3), RSI (14), MACD (12,26,9), Bollinger (20,2), VWAP ve ATR (14)
göstergelerinin ortak sinyalini puanlayıp açıkça:
  - ALINIR
  - SATILIR
  - BEKLE
kararı ve destekleyici nedenlerini üretir.

NOT: Çıktılar yalnızca teknik gösterge tabanlı bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import json
import math
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from alarms import send_telegram_message, send_windows_toast
from assets import COIN_LIST
from db import get_settings, init_db, save_coin_scan
from fetcher import DEFAULT_HEADERS, log_line


TIMEFRAME_PROFILES = {
    "1h": {
        "label": "Kısa Vade (Saatlik)",
        "interval": "1h",
        "limit": 120,
        "vwap_bars": 24,
        "target_atr": 2.2,
        "stop_atr": 1.3,
    },
    "1d": {
        "label": "Orta Vade (5–10 Gün)",
        "interval": "1d",
        "limit": 120,
        "vwap_bars": 14,
        "target_atr": 2.8,
        "stop_atr": 1.5,
    },
}


def _fetch_binance_klines_tf(pair: str, interval: str = "1h", limit: int = 120) -> list[dict]:
    url = f"https://api.binance.com/api/v3/klines?symbol={pair}&interval={interval}&limit={limit}"
    req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            rows = json.loads(r.read().decode("utf-8", errors="replace"))
        return [
            {
                "ts": int(row[0]),
                "open": float(row[1]),
                "high": float(row[2]),
                "low": float(row[3]),
                "close": float(row[4]),
                "volume": float(row[7]),
            }
            for row in rows
        ]
    except Exception:
        return []


def _ema(values: list[float], p: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if len(values) < p:
        return out
    k = 2.0 / (p + 1.0)
    e = sum(values[:p]) / p
    out[p - 1] = e
    for i in range(p, len(values)):
        e = values[i] * k + e * (1.0 - k)
        out[i] = e
    return out


def _rsi(values: list[float], p: int = 14) -> float | None:
    if len(values) <= p:
        return None
    gains = [max(0.0, values[i] - values[i - 1]) for i in range(1, len(values))]
    losses = [max(0.0, values[i - 1] - values[i]) for i in range(1, len(values))]
    ag = sum(gains[:p]) / p
    al = sum(losses[:p]) / p
    for i in range(p, len(gains)):
        ag = (ag * (p - 1) + gains[i]) / p
        al = (al * (p - 1) + losses[i]) / p
    if al == 0:
        return 100.0
    return 100.0 - (100.0 / (1.0 + ag / al))


def _atr(candles: list[dict], p: int = 14) -> list[float | None]:
    out: list[float | None] = [None] * len(candles)
    if len(candles) <= p:
        return out
    trs = [candles[0]["high"] - candles[0]["low"]]
    for i in range(1, len(candles)):
        pc = candles[i - 1]["close"]
        trs.append(max(candles[i]["high"] - candles[i]["low"], abs(candles[i]["high"] - pc), abs(candles[i]["low"] - pc)))
    a = sum(trs[1 : p + 1]) / p
    out[p] = a
    for i in range(p + 1, len(candles)):
        a = (a * (p - 1) + trs[i]) / p
        out[i] = a
    return out


def _supertrend_dir(candles: list[dict], p: int = 10, mult: float = 3.0) -> tuple[int, float | None, bool]:
    """Döndürür: (yön: 1 AL / -1 SAT, seviye, son mumda yön değişti mi)"""
    atr = _atr(candles, p)
    upper = lower = 0.0
    trend = 1
    prev_trend = 1
    last_line = None
    flipped = False
    initialized = False
    for i, c in enumerate(candles):
        if atr[i] is None:
            continue
        hl2 = (c["high"] + c["low"]) / 2.0
        bu = hl2 + mult * atr[i]
        bl = hl2 - mult * atr[i]
        if not initialized:
            upper, lower = bu, bl
            trend = 1 if c["close"] >= hl2 else -1
            prev_trend = trend
            initialized = True
        else:
            prev_trend = trend
            upper = bu if (bu < upper or candles[i - 1]["close"] > upper) else upper
            lower = bl if (bl > lower or candles[i - 1]["close"] < lower) else lower
            if trend == 1 and c["close"] < lower:
                trend = -1
            elif trend == -1 and c["close"] > upper:
                trend = 1
        last_line = lower if trend == 1 else upper
        flipped = (trend != prev_trend)
    return trend, last_line, flipped


def _macd(values: list[float]) -> tuple[float | None, float | None, float | None, float | None]:
    e12 = _ema(values, 12)
    e26 = _ema(values, 26)
    line = [(e12[i] - e26[i]) if (e12[i] is not None and e26[i] is not None) else None for i in range(len(values))]
    valid = [v for v in line if v is not None]
    if len(valid) < 11:
        return None, None, None, None
    sig = _ema(valid, 9)
    if sig[-1] is None or sig[-2] is None:
        return valid[-1], None, None, None
    hist_now = valid[-1] - sig[-1]
    hist_prev = valid[-2] - sig[-2]
    return valid[-1], sig[-1], hist_now, hist_prev


def _bb(values: list[float], p: int = 20, mult: float = 2.0) -> tuple[float | None, float | None]:
    if len(values) < p:
        return None, None
    w = values[-p:]
    mean = sum(w) / p
    sd = math.sqrt(sum((x - mean) ** 2 for x in w) / p)
    return mean - mult * sd, mean + mult * sd


def _vwap(candles: list[dict], window: int = 24) -> float:
    cpv = 0.0
    cv = 0.0
    for c in candles[-window:]:
        tp = (c["high"] + c["low"] + c["close"]) / 3.0
        v = c["volume"] if c["volume"] > 0 else 1.0
        cpv += tp * v
        cv += v
    return cpv / cv if cv > 0 else candles[-1]["close"]


def evaluate_coin(symbol: str, name: str, candles: list[dict], scan_at: str, timeframe: str = "1h") -> dict | None:
    prof = TIMEFRAME_PROFILES.get(timeframe, TIMEFRAME_PROFILES["1h"])
    if len(candles) < 60:
        return None
    closes = [c["close"] for c in candles]
    price = closes[-1]

    ema20_arr = _ema(closes, 20)
    ema20 = ema20_arr[-1]
    ema20_prev = ema20_arr[-3] if len(ema20_arr) >= 3 else ema20
    st_dir, st_line, st_flip = _supertrend_dir(candles, 10, 3.0)
    rsi14 = _rsi(closes, 14)
    macd_l, macd_s, hist_now, hist_prev = _macd(closes)
    bb_low, bb_up = _bb(closes, 20, 2.0)
    vwap = _vwap(candles, window=prof["vwap_bars"])
    atr_arr = _atr(candles, 14)
    atr14 = atr_arr[-1] or (price * 0.025)

    bull_pts = 0
    bear_pts = 0
    reasons_bull = []
    reasons_bear = []
    tags = []

    # 1) Supertrend (en güçlü yön sinyali)
    if st_dir == 1:
        bull_pts += 22 + (6 if st_flip else 0)
        reasons_bull.append("Supertrend yeni AL verdi" if st_flip else "Supertrend AL")
        tags.append({"label": "ST AL", "tone": "bull"})
    else:
        bear_pts += 22 + (6 if st_flip else 0)
        reasons_bear.append("Supertrend yeni SAT verdi" if st_flip else "Supertrend SAT")
        tags.append({"label": "ST SAT", "tone": "bear"})

    # 2) EMA 20
    if ema20 is not None:
        if price >= ema20 and ema20 >= (ema20_prev or ema20):
            bull_pts += 18
            reasons_bull.append("Fiyat EMA20 üstünde (yükselen)")
            tags.append({"label": "EMA20+", "tone": "bull"})
        elif price < ema20 and ema20 <= (ema20_prev or ema20):
            bear_pts += 18
            reasons_bear.append("Fiyat EMA20 altında (düşen)")
            tags.append({"label": "EMA20-", "tone": "bear"})
        else:
            tags.append({"label": "EMA20~", "tone": "flat"})

    # 3) MACD
    if hist_now is not None and hist_prev is not None:
        if hist_now > 0 and hist_now >= hist_prev:
            bull_pts += 18
            reasons_bull.append("MACD pozitif momentum")
            tags.append({"label": "MACD+", "tone": "bull"})
        elif hist_now < 0 and hist_now <= hist_prev:
            bear_pts += 18
            reasons_bear.append("MACD negatif momentum")
            tags.append({"label": "MACD-", "tone": "bear"})
        else:
            tags.append({"label": "MACD~", "tone": "flat"})

    # 4) RSI (14)
    if rsi14 is not None:
        if rsi14 <= 33:
            bull_pts += 20
            reasons_bull.append(f"RSI {rsi14:.1f} aşırı satım (tepki)")
            tags.append({"label": f"RSI {rsi14:.0f}", "tone": "bull"})
        elif 42 <= rsi14 <= 62 and st_dir == 1:
            bull_pts += 10
            reasons_bull.append(f"RSI {rsi14:.1f} sağlıklı")
            tags.append({"label": f"RSI {rsi14:.0f}", "tone": "bull"})
        elif rsi14 >= 72:
            bear_pts += 20
            reasons_bear.append(f"RSI {rsi14:.1f} aşırı alım (satım baskısı)")
            tags.append({"label": f"RSI {rsi14:.0f}", "tone": "bear"})
        elif rsi14 < 45 and st_dir == -1:
            bear_pts += 10
            reasons_bear.append(f"RSI {rsi14:.1f} zayıf")
            tags.append({"label": f"RSI {rsi14:.0f}", "tone": "bear"})
        else:
            tags.append({"label": f"RSI {rsi14:.0f}", "tone": "flat"})

    # 5) Bollinger Bandı
    if bb_low is not None and bb_up is not None:
        if price <= bb_low * 1.012:
            bull_pts += 12
            reasons_bull.append("Bollinger alt bandında")
            tags.append({"label": "BB Alt", "tone": "bull"})
        elif price >= bb_up * 0.992:
            bear_pts += 12
            reasons_bear.append("Bollinger üst bandında")
            tags.append({"label": "BB Üst", "tone": "bear"})

    # 6) VWAP (7 günlük)
    if price >= vwap:
        bull_pts += 10
        reasons_bull.append("VWAP üstünde")
        tags.append({"label": "VWAP+", "tone": "bull"})
    else:
        bear_pts += 10
        reasons_bear.append("VWAP altında")
        tags.append({"label": "VWAP-", "tone": "bear"})

    # 0-100 arası net skor (50 = nötr)
    raw_score = 50.0 + (bull_pts - bear_pts) * 0.48
    score = max(5.0, min(95.0, round(raw_score, 1)))

    t_mult = prof["target_atr"]
    s_mult = prof["stop_atr"]

    # Seçici karar kuralı: en az 4 göstergenin aynı yönde uyuşması gerekiyor
    if score >= 76 and len(reasons_bull) >= 4:
        action = "buy"
        verdict = "ALINIR"
        reason_text = " · ".join(reasons_bull[:4])
        target_price = price + t_mult * atr14
        stop_price = max(0.0, price - s_mult * atr14)
        if st_line and st_line < price:
            stop_price = max(stop_price, st_line * 0.995)
    elif score <= 24 and len(reasons_bear) >= 4:
        action = "sell"
        verdict = "SATILIR"
        reason_text = " · ".join(reasons_bear[:4])
        target_price = max(0.0, price - (t_mult * 0.9) * atr14)
        stop_price = price + s_mult * atr14
    else:
        action = "wait"
        verdict = "BEKLE"
        top_r = (reasons_bull[:2] if bull_pts >= bear_pts else reasons_bear[:2]) or ["Sinyaller karışık"]
        reason_text = " · ".join(top_r)
        target_price = price + (t_mult * 0.75) * atr14
        stop_price = max(0.0, price - (s_mult * 0.85) * atr14)

    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "name": name,
        "scan_at": scan_at,
        "price": price,
        "action": action,
        "verdict": verdict,
        "score": score,
        "rsi14": round(rsi14, 1) if rsi14 is not None else None,
        "supertrend_dir": st_dir,
        "ema20": ema20,
        "macd_hist": hist_now,
        "vwap": vwap,
        "atr14": atr14,
        "target_price": target_price,
        "stop_price": stop_price,
        "reasons": reason_text,
        "tags_json": json.dumps(tags, ensure_ascii=False),
    }


def run_coin_scanner(timeframes: list[str] | None = None, notify: bool = True, verbose: bool = True) -> dict:
    """Tüm 40 coini Kısa Vade (1H) ve Orta Vade (1D / 5-10 gün) indikatörlerle tarar."""
    tfs = timeframes or ["1h", "1d"]
    scan_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    init_db()
    summary_by_tf = {}
    notif_lines = []

    for tf in tfs:
        prof = TIMEFRAME_PROFILES.get(tf)
        if not prof:
            continue
        log_line(f"[{scan_at}] Coin taraması ({prof['label']} - {tf}) başlatıldı...", verbose)
        results: list[dict] = []

        def _work(entry):
            sym, name, pair, _aliases = entry
            cdl = _fetch_binance_klines_tf(pair, interval=prof["interval"], limit=prof["limit"])
            return evaluate_coin(sym, name, cdl, scan_at, timeframe=tf)

        with ThreadPoolExecutor(max_workers=10) as ex:
            futs = [ex.submit(_work, c) for c in COIN_LIST]
            for f in as_completed(futs):
                res = f.result()
                if res:
                    results.append(res)

        results.sort(key=lambda x: x["score"], reverse=True)
        save_coin_scan(results)

        buys = [x for x in results if x["action"] == "buy"]
        sells = [x for x in results if x["action"] == "sell"]
        waits = [x for x in results if x["action"] == "wait"]
        summary_by_tf[tf] = {
            "total": len(results),
            "buy_count": len(buys),
            "sell_count": len(sells),
            "wait_count": len(waits),
            "top_buys": [x["symbol"] for x in buys[:5]],
            "top_sells": [x["symbol"] for x in sells[:5]],
        }
        log_line(
            f"[{scan_at}] {prof['label']} bitti: {len(results)}/{len(COIN_LIST)} | "
            f"ALINIR={len(buys)}, SATILIR={len(sells)}, BEKLE={len(waits)}",
            verbose,
        )
        if buys or sells:
            part = f"{prof['label']}: "
            segs = []
            if buys:
                segs.append("AL " + ", ".join(x["symbol"] for x in buys[:4]))
            if sells:
                segs.append("SAT " + ", ".join(x["symbol"] for x in sells[:4]))
            notif_lines.append(part + " | ".join(segs))

    if notify and notif_lines:
        settings = get_settings()
        msg = " • ".join(notif_lines)
        if settings["windows_toast"]:
            send_windows_toast("Coin İndikatör Taraması (1S / 5-10G)", msg)
        if settings["telegram_enabled"] and settings["telegram_token"] and settings["telegram_chat_id"]:
            send_telegram_message(
                settings["telegram_token"],
                settings["telegram_chat_id"],
                "📊 Coin İndikatör Taraması\n" + "\n".join(notif_lines) + "\n\n(Teknik gösterge özetidir, YTD.)",
            )

    return {"scan_at": scan_at, "timeframes": summary_by_tf}


if __name__ == "__main__":
    if sys.stdout is not None:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    run_coin_scanner(timeframes=["1h", "1d"], notify=True, verbose=(sys.stdout is not None))
