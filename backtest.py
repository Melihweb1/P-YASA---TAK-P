# -*- coding: utf-8 -*-
"""
Strateji Backtest Simülatörü (Gerçek Geçmiş Mum Verisi Üzerinden).
Desteklenen stratejiler:
  - supertrend_ema : Supertrend (10,3) AL + Fiyat > EMA 20
  - ema_cross      : EMA 12 / EMA 26 kesişimi
  - rsi_reversion  : RSI(14) <= 32 al, RSI(14) >= 68 sat
  - macd_trend     : MACD çizgisi Sinyal çizgisini yukarı kestiğinde al, aşağı kestiğinde sat

NOT: Geçmiş performans gelecek getiriyi garanti etmez; bilgi amaçlıdır.
"""
from analyzer import fetch_chart_candles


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


def _rsi_series(values: list[float], p: int = 14) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if len(values) <= p:
        return out
    ag = sum(max(0.0, values[i] - values[i - 1]) for i in range(1, p + 1)) / p
    al = sum(max(0.0, values[i - 1] - values[i]) for i in range(1, p + 1)) / p
    out[p] = 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)
    for i in range(p + 1, len(values)):
        d = values[i] - values[i - 1]
        ag = (ag * (p - 1) + max(0.0, d)) / p
        al = (al * (p - 1) + max(0.0, -d)) / p
        out[p if i == p else i] = 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)
    return out


def _supertrend_dirs(candles: list[dict], p: int = 10, mult: float = 3.0) -> list[int]:
    n = len(candles)
    trs = [candles[0]["high"] - candles[0]["low"]]
    for i in range(1, n):
        pc = candles[i - 1]["close"]
        trs.append(max(candles[i]["high"] - candles[i]["low"], abs(candles[i]["high"] - pc), abs(candles[i]["low"] - pc)))
    atr: list[float | None] = [None] * n
    if n > p:
        a = sum(trs[1 : p + 1]) / p
        atr[p] = a
        for i in range(p + 1, n):
            a = (a * (p - 1) + trs[i]) / p
            atr[i] = a

    dirs = [0] * n
    upper = lower = 0.0
    trend = 1
    inited = False
    for i, c in enumerate(candles):
        if atr[i] is None:
            continue
        hl2 = (c["high"] + c["low"]) / 2.0
        bu = hl2 + mult * atr[i]
        bl = hl2 - mult * atr[i]
        if not inited:
            upper, lower = bu, bl
            trend = 1 if c["close"] >= hl2 else -1
            inited = True
        else:
            upper = bu if (bu < upper or candles[i - 1]["close"] > upper) else upper
            lower = bl if (bl > lower or candles[i - 1]["close"] < lower) else lower
            if trend == 1 and c["close"] < lower:
                trend = -1
            elif trend == -1 and c["close"] > upper:
                trend = 1
        dirs[i] = trend
    return dirs


def run_backtest(
    symbol: str,
    strategy: str = "supertrend_ema",
    range_str: str = "1y",
    capital: float = 10000.0,
    fee_pct: float = 0.1,
) -> dict:
    candles = fetch_chart_candles(symbol.upper(), range_str=range_str)
    if not candles or len(candles) < 40:
        return {"error": "Backtest için yeterli geçmiş mum verisi bulunamadı."}

    closes = [c["close"] for c in candles]
    n = len(candles)
    ema12 = _ema(closes, 12)
    ema20 = _ema(closes, 20)
    ema26 = _ema(closes, 26)
    rsi = _rsi_series(closes, 14)
    st_dirs = _supertrend_dirs(candles, 10, 3.0)

    macd_line = [(ema12[i] - ema26[i]) if (ema12[i] is not None and ema26[i] is not None) else None for i in range(n)]
    valid_m = [v for v in macd_line if v is not None]
    sig_short = _ema(valid_m, 9)
    macd_sig: list[float | None] = [None] * n
    vi = 0
    for i in range(n):
        if macd_line[i] is not None:
            macd_sig[i] = sig_short[vi]
            vi += 1

    fee = max(0.0, min(1.0, fee_pct)) / 100.0
    cash = float(capital)
    units = 0.0
    entry_price = 0.0
    entry_date = ""
    trades = []
    equity_curve = []
    peak = cash
    max_dd = 0.0

    start_i = 28
    bh_start = closes[start_i]

    for i in range(start_i, n):
        p = closes[i]
        d = candles[i]["date"]
        buy_sig = False
        sell_sig = False

        if strategy == "supertrend_ema":
            if st_dirs[i] == 1 and ema20[i] is not None and p >= ema20[i]:
                buy_sig = True
            elif st_dirs[i] == -1:
                sell_sig = True
        elif strategy == "ema_cross":
            if ema12[i] is not None and ema26[i] is not None and ema12[i - 1] is not None and ema26[i - 1] is not None:
                if ema12[i - 1] <= ema26[i - 1] and ema12[i] > ema26[i]:
                    buy_sig = True
                elif ema12[i - 1] >= ema26[i - 1] and ema12[i] < ema26[i]:
                    sell_sig = True
        elif strategy == "rsi_reversion":
            if rsi[i] is not None:
                if rsi[i] <= 34:
                    buy_sig = True
                elif rsi[i] >= 68:
                    sell_sig = True
        elif strategy == "macd_trend":
            if macd_line[i] is not None and macd_sig[i] is not None and macd_line[i - 1] is not None and macd_sig[i - 1] is not None:
                if macd_line[i - 1] <= macd_sig[i - 1] and macd_line[i] > macd_sig[i]:
                    buy_sig = True
                elif macd_line[i - 1] >= macd_sig[i - 1] and macd_line[i] < macd_sig[i]:
                    sell_sig = True

        if units == 0.0 and buy_sig:
            units = (cash * (1.0 - fee)) / p
            cash = 0.0
            entry_price = p
            entry_date = d
        elif units > 0.0 and sell_sig:
            proceeds = units * p * (1.0 - fee)
            pnl_pct = ((p / entry_price) - 1.0) * 100.0 if entry_price > 0 else 0.0
            trades.append({
                "entry_date": entry_date,
                "exit_date": d,
                "entry_price": round(entry_price, 6),
                "exit_price": round(p, 6),
                "pnl_pct": round(pnl_pct, 2),
                "win": pnl_pct > 0,
            })
            cash = proceeds
            units = 0.0

        eq = cash + units * p
        if eq > peak:
            peak = eq
        dd = ((peak - eq) / peak) * 100.0 if peak > 0 else 0.0
        if dd > max_dd:
            max_dd = dd
        bh_eq = capital * (p / bh_start) if bh_start > 0 else capital
        equity_curve.append({"date": d, "equity": round(eq, 2), "buy_hold": round(bh_eq, 2)})

    # Son kapanışta açık pozisyon varsa sanal değerini yansıt
    final_eq = cash + units * closes[-1]
    net_ret_pct = ((final_eq / capital) - 1.0) * 100.0
    bh_ret_pct = ((closes[-1] / bh_start) - 1.0) * 100.0 if bh_start > 0 else 0.0
    wins = sum(1 for t in trades if t["win"])
    win_rate = (wins / len(trades) * 100.0) if trades else 0.0

    # Örneklem seyreltme (UI grafiği için max 140 nokta)
    step = max(1, len(equity_curve) // 140)
    sampled_curve = equity_curve[::step]
    if sampled_curve and sampled_curve[-1] != equity_curve[-1]:
        sampled_curve.append(equity_curve[-1])

    strategy_labels = {
        "supertrend_ema": "Supertrend + EMA 20",
        "ema_cross": "EMA 12 / 26 Kesişim",
        "rsi_reversion": "RSI Tepki (34 / 68)",
        "macd_trend": "MACD Kesişim",
    }

    return {
        "symbol": symbol.upper(),
        "strategy": strategy,
        "strategy_label": strategy_labels.get(strategy, strategy),
        "range": range_str,
        "candles_used": n - start_i,
        "initial_capital": round(capital, 2),
        "final_equity": round(final_eq, 2),
        "net_return_pct": round(net_ret_pct, 2),
        "buy_hold_return_pct": round(bh_ret_pct, 2),
        "outperformance_pct": round(net_ret_pct - bh_ret_pct, 2),
        "max_drawdown_pct": round(max_dd, 2),
        "trade_count": len(trades),
        "win_count": wins,
        "win_rate_pct": round(win_rate, 1),
        "open_position": units > 0.0,
        "trades": list(reversed(trades[-20:])),
        "curve": sampled_curve,
    }
