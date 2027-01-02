# -*- coding: utf-8 -*-
"""
Sanal Otomatik İşlem Botu (Paper Trading — ₺100.000 TL, %100 Risksiz).
Gerçek para veya borsa API anahtarı KULLANMAZ.
Canlı Binance fiyatları (USD/TRY ile anlık TL karşılığı) ve coin_signals (1h / 1d)
indikatör + destek/direnç seviyeleriyle gerçek grafikte AL/SAT işaretçili sanal işlem yapar.
"""
import threading
import time
from datetime import datetime, timezone

from alarms import push_custom_alert
from db import (
    get_asset_analysis,
    get_conn,
    get_latest_coin_scan,
    get_latest_price_value,
    get_latest_prices_map,
    query_analysis,
    run_queries,
)
from fetcher import _get_cached_usd_try, get_live_crypto_price, get_live_crypto_prices

_PAPER_LOCK = threading.RLock()
# Stop-Loss veya Zaman Stopu ile kapanan coini 30 dk boyunca hemen geri almamak için soğuma süresi
_RECENT_STOP_COOLDOWN: dict[tuple[str, str], float] = {}
_STOP_COOLDOWN_SEC = 1800.0

DEFAULT_CONFIG = {
    "enabled": False,
    "timeframe": "1h",
    "bot_scope": "all",
    "initial_cash": 100000.0,
    "cash": 100000.0,
    "order_size_usd": 15000.0,  # TL cinsinden işlem tutarı (geriye dönük sütun adı korunur)
    "max_positions": 5,
    "stop_loss_pct": 2.0,
    "take_profit_pct": 8.0,
    "commission_pct": 0.1,
    "daily_loss_limit_pct": 6.0,
    "breakeven_trigger_pct": 1.0,
    "trailing_stop_pct": 1.2,
    "auto_orders_enabled": True,
    "smart_entry_filter": True,
    "time_stop_min": 60,
    "dca_enabled": True,
    "notify_opportunities": True,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _get_usd_try() -> float:
    val = _get_cached_usd_try(max_age_sec=60.0)
    if not val or float(val) <= 0:
        val = get_latest_price_value("USD/TRY")
    return float(val) if val and float(val) > 0 else 50.0


def _curr_sym(currency: str | None) -> str:
    c = str(currency or "USD").upper()
    if c == "TRY":
        return "₺"
    if c == "USD":
        return "$"
    if c == "EUR":
        return "€"
    if c == "GBP":
        return "£"
    return c


def _fmt_native(val: float, currency: str | None) -> str:
    cs = _curr_sym(currency)
    if cs == "₺":
        return f"{float(val):,.4g} ₺" if float(val) < 1 else f"{float(val):,.2f} ₺"
    return f"{cs}{float(val):,.4f}" if float(val) < 10 else f"{cs}{float(val):,.2f}"


def _canonical_symbol(symbol: str) -> str:
    s = (symbol or "").upper().strip()
    if not s:
        return ""
    if s.endswith("-USD"):
        s = s[:-4]
    elif s.endswith(".IS"):
        s = s[:-3]
    return s


def _get_assets_meta_map(symbols: list[str]) -> dict[str, dict]:
    """Verilen semboller için assets + latest_prices bilgisini (para birimi, kategori, fiyat) döner."""
    raw = sorted({(s or "").upper().strip() for s in symbols if s and str(s).strip()})
    if not raw:
        return {}
    expanded = set(raw)
    for s in raw:
        expanded.add(_canonical_symbol(s))
        expanded.add(f"{s}.IS")
        expanded.add(f"{s}-USD")
    q_syms = sorted(expanded)
    placeholders = ",".join("?" for _ in q_syms)
    out: dict[str, dict] = {}
    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT a.symbol, a.name, a.currency, a.primary_category,
                   l.price, l.price_try, l.change_pct, l.day_low, l.day_high
            FROM assets a
            LEFT JOIN latest_prices l ON UPPER(a.symbol) = UPPER(l.symbol)
            WHERE UPPER(a.symbol) IN ({placeholders})
            """,
            tuple(q_syms),
        ).fetchall()
    by_upper = {str(r["symbol"]).upper(): dict(r) for r in rows}
    for s in raw:
        row = by_upper.get(s) or by_upper.get(_canonical_symbol(s)) or by_upper.get(f"{s}.IS") or by_upper.get(f"{s}-USD")
        if row:
            out[s] = row
    return out


def _get_asset_fx_to_try(symbol: str, meta_map: dict[str, dict] | None = None, usd_try: float | None = None) -> tuple[float, str]:
    """Varlığın kendi para biriminden TL'ye dönüşüm çarpanını ve para birimini döner."""
    sym = (symbol or "").upper().strip()
    meta = (meta_map or {}).get(sym)
    if meta is None and sym:
        meta = _get_assets_meta_map([sym]).get(sym)
    curr = str((meta or {}).get("currency") or "USD").upper()
    if curr == "TRY":
        return 1.0, "TRY"
    if curr == "USD":
        return float(usd_try if (usd_try and usd_try > 0) else _get_usd_try()), "USD"
    # EUR / GBP / diğer dövizler: price_try / price oranından hesapla
    if meta and meta.get("price") and meta.get("price_try") and float(meta["price"]) > 0 and float(meta["price_try"]) > 0:
        return float(meta["price_try"]) / float(meta["price"]), curr
    return float(usd_try if (usd_try and usd_try > 0) else _get_usd_try()), curr


def _get_live_coin_price(symbol: str, max_age_sec: float = 3.0) -> float | None:
    """Tüm varlık sınıfları için (Coin -> canlı Binance, BIST/Altın/Döviz/Yabancı -> latest_prices) fiyat döner."""
    sym = (symbol or "").upper().strip()
    if not sym:
        return None
    meta = _get_assets_meta_map([sym]).get(sym)
    cat = str((meta or {}).get("primary_category") or "").lower()
    if not meta or cat == "coin":
        live = get_live_crypto_price(_canonical_symbol(sym), max_age_sec=max_age_sec)
        if live and live > 0:
            return float(live)
    if meta and meta.get("price") is not None and float(meta["price"]) > 0:
        return float(meta["price"])
    db_val = get_latest_price_value(sym) or get_latest_price_value(_canonical_symbol(sym))
    return float(db_val) if db_val and float(db_val) > 0 else None


def _get_live_coin_prices(symbols: list[str], max_age_sec: float = 3.0) -> tuple[dict[str, float], str | None, str | None]:
    """Çoklu varlık fiyat haritası (Coin -> Binance canlı, BIST/Altın/Döviz/Yabancı -> DB latest_prices)."""
    clean = sorted({(s or "").upper().strip() for s in symbols if s and str(s).strip()})
    if not clean:
        return {}, None, None
    meta_map = _get_assets_meta_map(clean)
    coin_syms = []
    prices: dict[str, float] = {}
    for s in clean:
        m = meta_map.get(s)
        if not m or str(m.get("primary_category") or "").lower() == "coin":
            coin_syms.append(s)
        elif m.get("price") is not None and float(m["price"]) > 0:
            prices[s] = float(m["price"])

    updated_at, source = None, "Piyasa"
    if coin_syms:
        c_prices, updated_at, source = get_live_crypto_prices(coin_syms, max_age_sec=max_age_sec)
        for s, v in c_prices.items():
            if v and v > 0:
                prices[s] = float(v)

    missing = [s for s in clean if s not in prices or not prices[s]]
    if missing:
        for s in missing:
            m = meta_map.get(s)
            if m and m.get("price") is not None and float(m["price"]) > 0:
                prices[s] = float(m["price"])
        still_missing = [s for s in missing if s not in prices]
        if still_missing:
            db_map = get_latest_prices_map(still_missing)
            for s, val in db_map.items():
                if val and val > 0:
                    prices[s] = float(val)
    return prices, updated_at, source


def get_asset_price_and_ai_verdict(symbol: str) -> dict:
    """
    Herhangi bir varlık (Coin, BIST, Yabancı Hisse, Altın, Döviz, Endeks) için
    canlı fiyat + para birimi + net AI 'ALINIR / ALINMAZ / BEKLE' yorumu döndürür.
    """
    raw_sym = (symbol or "").upper().strip()
    meta_map = _get_assets_meta_map([raw_sym])
    meta = meta_map.get(raw_sym)
    sym = str(meta["symbol"]).upper() if meta else raw_sym
    name = str(meta["name"]) if meta else sym
    category = str(meta.get("primary_category") or "coin").lower() if meta else "coin"
    usd_try = _get_usd_try()
    fx_to_try, currency = _get_asset_fx_to_try(raw_sym, meta_map=meta_map, usd_try=usd_try)

    price = _get_live_coin_price(sym, max_age_sec=3.0)
    price_try = round(price * fx_to_try, 4) if (price and price > 0) else None
    change_pct = float(meta["change_pct"]) if (meta and meta.get("change_pct") is not None) else None

    # 1) Coin ise önce taze coin_signals (1h) taramasına bak
    coin_sig = None
    if category == "coin":
        try:
            scan_1h = get_latest_coin_scan(action_filter="all", timeframe="1h").get("items", [])
            coin_sig = next((x for x in scan_1h if str(x.get("symbol") or "").upper() in (sym, _canonical_symbol(sym))), None)
        except Exception:
            coin_sig = None

    # 2) Tüm varlıklar için daily_analysis teknik analizini çek
    da = get_asset_analysis(sym) or get_asset_analysis(_canonical_symbol(sym))

    action = "wait"
    verdict = "BEKLE"
    score = 50.0
    rsi14 = None
    stop_price = None
    target_price = None
    rr_ratio = None
    comment = ""
    warnings: list[str] = []

    if coin_sig:
        score = float(coin_sig.get("score") or 50.0)
        rsi14 = float(coin_sig["rsi14"]) if coin_sig.get("rsi14") is not None else None
        stop_price = float(coin_sig["stop_price"]) if coin_sig.get("stop_price") else None
        target_price = float(coin_sig["target_price"]) if coin_sig.get("target_price") else None
        raw_act = str(coin_sig.get("action") or "wait").lower()
        st_dir = coin_sig.get("supertrend_dir")
        macd_h = coin_sig.get("macd_hist")
        rsn = str(coin_sig.get("reasons") or "").strip()

        if rsi14 is not None and rsi14 >= 68.0:
            warnings.append(f"RSI {rsi14:.0f} ile aşırı alım/FOMO bölgesinde")
        if st_dir is not None and int(st_dir) < 0:
            warnings.append("Supertrend düşüş yönünde")
        if macd_h is not None and float(macd_h) < 0:
            warnings.append("MACD momentum negatif")

        if raw_act == "buy" and not warnings:
            action, verdict = "buy", "ALINIR"
            comment = f"Çoklu indikatör alım onayı güçlü (Skor {score:.0f}/100). {rsn}. Kademeli giriş + Kâr Kilidi ile uygun."
        elif raw_act == "sell" or score <= 38.0 or (rsi14 is not None and rsi14 >= 72.0):
            action, verdict = "avoid", "ALINMAZ"
            w_txt = " · ".join(warnings) if warnings else (rsn or "Satış baskısı baskın")
            comment = f"Şu an giriş riskli (Skor {score:.0f}/100): {w_txt}. Düşüş/düzeltme bitmeden alım önerilmez."
        else:
            action, verdict = "wait", "BEKLE"
            w_txt = f" Dikkat: {', '.join(warnings)}." if warnings else ""
            comment = f"Sinyaller karmaşık (Skor {score:.0f}/100). {rsn}.{w_txt} Net kırılım veya destek testi beklenmeli."
    elif da:
        score = float(da.get("score") or 50.0)
        rsi14 = float(da["rsi14"]) if da.get("rsi14") is not None else None
        stop_price = float(da["stop_ref"]) if da.get("stop_ref") else None
        target_price = float(da["resistance_high"] or da.get("resistance_low") or 0) or None
        rr_ratio = float(da["rr_ratio"]) if da.get("rr_ratio") is not None else None
        sma20 = float(da["sma20"]) if da.get("sma20") is not None else None
        sma50 = float(da["sma50"]) if da.get("sma50") is not None else None
        da_summary = str(da.get("summary_tr") or "").strip()

        if rsi14 is not None and rsi14 >= 70.0:
            warnings.append(f"RSI {rsi14:.0f} aşırı alım riski")
        if price and sma20 and price < sma20 * 0.985:
            warnings.append("20g ortalamanın altında")
        if price and sma50 and price < sma50 * 0.98:
            warnings.append("50g trend desteğinin altında")

        if (score >= 64.0 and (rsi14 is None or rsi14 < 68.0)) or (rsi14 is not None and rsi14 <= 34.0 and score >= 52.0):
            action, verdict = "buy", "ALINIR"
            comment = f"Teknik görünüm alım için uygun (Skor {score:.0f}/100). {da_summary}"
        elif score <= 42.0 or (rsi14 is not None and rsi14 >= 72.0):
            action, verdict = "avoid", "ALINMAZ"
            w_txt = " · ".join(warnings) if warnings else "Trend zayıf veya dirençte"
            comment = f"Şu an alım için riskli (Skor {score:.0f}/100): {w_txt}. {da_summary}"
        else:
            action, verdict = "wait", "BEKLE"
            comment = f"Yatay / nötr görünüm (Skor {score:.0f}/100). {da_summary}"
    else:
        # Günlük teknik analiz henüz hesaplanmadıysa gün içi konum ve değişimden anlık ön yorum üret
        chg = change_pct or 0.0
        lo = float(meta["day_low"]) if (meta and meta.get("day_low")) else None
        hi = float(meta["day_high"]) if (meta and meta.get("day_high")) else None
        pos_pct = ((price - lo) / (hi - lo) * 100.0) if (price and lo and hi and hi > lo) else 50.0
        if chg >= 4.5 and pos_pct > 85:
            action, verdict, score = "avoid", "ALINMAZ", 36.0
            comment = f"Gün içinde +% {chg:.1f} ile zirveye yakın; tepeden alım (FOMO) riski yüksek, geri çekilme beklenmeli."
        elif chg <= -3.5:
            action, verdict, score = "avoid", "ALINMAZ", 34.0
            comment = f"Gün içinde %{chg:.1f} sert satış baskısı var; düşüş durulmadan giriş önerilmez."
        elif 0.4 <= chg <= 3.5 and 35 <= pos_pct <= 78:
            action, verdict, score = "buy", "ALINIR", 68.0
            comment = f"Gün içi pozitif momentum (+%{chg:.1f}) ve dengeli bant konumu (%{pos_pct:.0f}). Stop ile kademeli giriş uygun."
        else:
            action, verdict, score = "wait", "BEKLE", 52.0
            comment = f"Yatay seyir ({chg:+.2f}%). Net yön onayı veya destek geri çekilmesi beklenmeli."

    # Stop ve hedef seviyesi boşsa güvenli varsayılanları üret
    if price and price > 0:
        if not stop_price or stop_price >= price:
            stop_price = round(price * 0.975, 6)
        if not target_price or target_price <= price:
            target_price = round(price * 1.06, 6)
        if rr_ratio is None and stop_price < price < target_price:
            rr_ratio = round((target_price - price) / max(1e-9, price - stop_price), 2)

    return {
        "symbol": sym,
        "name": name,
        "category": category,
        "currency": currency,
        "price": price,
        "price_usd": price,  # geriye dönük uyumluluk
        "usd_try": round(usd_try, 4),
        "fx_to_try": round(fx_to_try, 4),
        "price_try": price_try,
        "change_pct": change_pct,
        "ai": {
            "action": action,
            "verdict": verdict,
            "score": round(score, 1),
            "rsi14": round(rsi14, 1) if rsi14 is not None else None,
            "stop_price": round(stop_price, 6) if stop_price else None,
            "target_price": round(target_price, 6) if target_price else None,
            "rr_ratio": rr_ratio,
            "comment": comment,
            "warnings": warnings,
        },
    }


def ensure_paper_account(owner: str) -> dict:
    own = (owner or "admin").strip().lower()
    with _PAPER_LOCK:
        with get_conn() as conn:
            row = conn.execute("SELECT * FROM paper_accounts WHERE owner = ?", (own,)).fetchone()
            if not row:
                now = _now_iso()
                conn.execute(
                    """
                    INSERT OR IGNORE INTO paper_accounts (
                        owner, enabled, timeframe, initial_cash, cash, order_size_usd,
                        max_positions, stop_loss_pct, take_profit_pct, commission_pct,
                        daily_loss_limit_pct, last_run_at, last_note, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        own, 0, DEFAULT_CONFIG["timeframe"],
                        DEFAULT_CONFIG["initial_cash"], DEFAULT_CONFIG["cash"],
                        DEFAULT_CONFIG["order_size_usd"], DEFAULT_CONFIG["max_positions"],
                        DEFAULT_CONFIG["stop_loss_pct"], DEFAULT_CONFIG["take_profit_pct"],
                        DEFAULT_CONFIG["commission_pct"], DEFAULT_CONFIG["daily_loss_limit_pct"],
                        None, "Hazır — sanal bakiye 100.000 ₺ (Kısa Vade 1H)", now,
                    ),
                )
                row = conn.execute("SELECT * FROM paper_accounts WHERE owner = ?", (own,)).fetchone()
            elif float(row["initial_cash"]) == 10000.0 and float(row["cash"]) == 10000.0:
                # Yalnızca eski boş $10.000 varsayılan hesap varsa 100.000 ₺ kısa vade moduna yükselt
                c_t, c_p = run_queries(conn, [
                    ("SELECT COUNT(*) FROM paper_trades WHERE owner = ?", (own,)),
                    ("SELECT COUNT(*) FROM paper_positions WHERE owner = ?", (own,)),
                ])
                if c_t.fetchone()[0] == 0 and c_p.fetchone()[0] == 0:
                    now = _now_iso()
                    conn.execute(
                        """
                        UPDATE paper_accounts
                        SET timeframe = '1h', initial_cash = 100000.0, cash = 100000.0,
                            order_size_usd = 15000.0, stop_loss_pct = 4.0, take_profit_pct = 8.0,
                            last_note = 'Hazır — sanal bakiye 100.000 ₺ (Kısa Vade 1H)', updated_at = ?
                        WHERE owner = ?
                        """,
                        (now, own),
                    )
                    row = conn.execute("SELECT * FROM paper_accounts WHERE owner = ?", (own,)).fetchone()
    d = dict(row)
    d["enabled"] = bool(d["enabled"])
    d["auto_orders_enabled"] = bool(d.get("auto_orders_enabled", 1))
    d["smart_entry_filter"] = bool(d.get("smart_entry_filter", 1))
    d["time_stop_min"] = int(d.get("time_stop_min", 60) or 0)
    d["dca_enabled"] = bool(d.get("dca_enabled", 1))
    d["notify_opportunities"] = bool(d.get("notify_opportunities", 1))
    raw_scope = str(d.get("bot_scope") or "all").lower().strip()
    d["bot_scope"] = raw_scope if raw_scope in ("all", "coin") else "all"
    d["currency"] = "TRY"
    d["order_size_try"] = float(d["order_size_usd"])
    return d


def update_paper_config(owner: str, updates: dict) -> dict:
    with _PAPER_LOCK:
        acc = ensure_paper_account(owner)
        enabled = bool(updates.get("enabled", acc["enabled"]))
        auto_orders = bool(updates.get("auto_orders_enabled", acc.get("auto_orders_enabled", True)))
        smart_entry = bool(updates.get("smart_entry_filter", acc.get("smart_entry_filter", True)))
        dca_enabled = bool(updates.get("dca_enabled", acc.get("dca_enabled", True)))
        notify_opp = bool(updates.get("notify_opportunities", acc.get("notify_opportunities", True)))
        raw_scope = str(updates.get("bot_scope", acc.get("bot_scope", "all"))).lower().strip()
        bot_scope = raw_scope if raw_scope in ("all", "coin") else "all"
        raw_tstop = updates.get("time_stop_min", acc.get("time_stop_min", 60))
        try:
            time_stop_min = max(0, min(1440, int(float(raw_tstop))))
        except Exception:
            time_stop_min = 60
        tf = str(updates.get("timeframe", acc["timeframe"])).lower()
        if tf not in ("1h", "1d"):
            tf = "1h"
        raw_order = updates.get("order_size_try", updates.get("order_size_usd", acc["order_size_usd"]))
        order_size = max(500.0, min(5000000.0, float(raw_order)))
        max_pos = max(1, min(20, int(updates.get("max_positions", acc["max_positions"]))))
        sl = max(0.5, min(50.0, float(updates.get("stop_loss_pct", acc["stop_loss_pct"]))))
        tp = max(0.5, min(200.0, float(updates.get("take_profit_pct", acc["take_profit_pct"]))))
        comm = max(0.0, min(2.0, float(updates.get("commission_pct", acc["commission_pct"]))))
        dll = max(1.0, min(50.0, float(updates.get("daily_loss_limit_pct", acc["daily_loss_limit_pct"]))))
        be_pct = max(0.0, min(50.0, float(updates.get("breakeven_trigger_pct", acc.get("breakeven_trigger_pct", 3.0)))))
        tr_pct = max(0.0, min(50.0, float(updates.get("trailing_stop_pct", acc.get("trailing_stop_pct", 3.0)))))
        now = _now_iso()

        with get_conn() as conn:
            conn.execute(
                """
                UPDATE paper_accounts
                SET enabled = ?, auto_orders_enabled = ?, smart_entry_filter = ?, time_stop_min = ?,
                    dca_enabled = ?, notify_opportunities = ?, bot_scope = ?, timeframe = ?, order_size_usd = ?,
                    max_positions = ?, stop_loss_pct = ?, take_profit_pct = ?, commission_pct = ?,
                    daily_loss_limit_pct = ?, breakeven_trigger_pct = ?, trailing_stop_pct = ?,
                    updated_at = ?
                WHERE owner = ?
                """,
                (
                    1 if enabled else 0,
                    1 if auto_orders else 0,
                    1 if smart_entry else 0,
                    time_stop_min,
                    1 if dca_enabled else 0,
                    1 if notify_opp else 0,
                    bot_scope,
                    tf,
                    order_size,
                    max_pos,
                    sl,
                    tp,
                    comm,
                    dll,
                    be_pct,
                    tr_pct,
                    now,
                    acc["owner"],
                ),
            )
            if not auto_orders:
                conn.execute(
                    "UPDATE paper_orders SET status = 'CANCELED' WHERE owner = ? AND status = 'OPEN' AND note LIKE '[OTO:%'",
                    (acc["owner"],),
                )
        updated_acc = ensure_paper_account(owner)
        if auto_orders:
            try:
                sync_auto_paper_orders(acc["owner"])
            except Exception:
                pass
        return updated_acc


def reset_paper_account(owner: str, initial_cash: float = 100000.0) -> dict:
    own = (owner or "admin").strip().lower()
    cap = max(1000.0, min(10000000.0, float(initial_cash or 100000.0)))
    with _PAPER_LOCK:
        ensure_paper_account(own)
        now = _now_iso()
        with get_conn() as conn:
            conn.execute("DELETE FROM paper_positions WHERE owner = ?", (own,))
            conn.execute("DELETE FROM paper_trades WHERE owner = ?", (own,))
            conn.execute("DELETE FROM paper_orders WHERE owner = ?", (own,))
            conn.execute(
                """
                UPDATE paper_accounts
                SET initial_cash = ?, cash = ?, last_run_at = ?, last_note = ?, updated_at = ?
                WHERE owner = ?
                """,
                (cap, cap, now, f"Hesap sıfırlandı ({cap:,.2f} ₺)", now, own),
            )
    return get_paper_summary(own)


def _clamp_levels(price_usd: float, stop_sig: float | None, target_sig: float | None, sl_pct: float, tp_pct: float) -> tuple[float, float]:
    """İndikatör destek/direnç seviyelerini kullanır; Stop-Loss ASLA kullanıcının sl_pct sınırından daha gevşek olmaz."""
    default_stop = price_usd * (1.0 - sl_pct / 100.0)
    default_target = price_usd * (1.0 + tp_pct / 100.0)

    stop_p = default_stop
    if stop_sig and 0 < float(stop_sig) < price_usd:
        dist = (price_usd - float(stop_sig)) / price_usd * 100.0
        # İndikatör desteği yalnızca kullanıcının Stop-Loss %'sinden daha sıkı (daha az riskli) ise kullanılır
        if 0.8 <= dist <= sl_pct:
            stop_p = float(stop_sig)

    target_p = default_target
    if target_sig and float(target_sig) > price_usd:
        dist = (float(target_sig) - price_usd) / price_usd * 100.0
        if 1.5 <= dist <= 35.0:
            target_p = float(target_sig)

    return stop_p, target_p


def _compute_profit_lock_stop(pos_row, acc: dict, live_usd: float) -> tuple[float, float, str, str]:
    """
    Kâr Kilitleme & Sert Düşüş Koruması (stop SADECE yukarı hareket eder):
      - Kâr >= +%1.0 olunca stop hemen alış+komisyon üstüne (+%0.35 net kâr) kilitlenir -> zarara dönmez!
      - Kâr >= +%2.0 olunca en az zirve kârının %50'sini kilitleyecek şekilde yukarı taşınır.
      - Kâr >= +%1.5 olunca sıkı İz Süren Stop (zirveden -%1.2 / trailing_stop_pct) devreye girer;
        sert düşüş başlarsa daha kârdayken satış emri tetiklenir!
    Döndürür: (new_stop, new_peak, new_mode, sl_order_note)
    """
    entry_usd = float(pos_row["entry_price"])
    cur_stop = float(pos_row["stop_price"]) if pos_row["stop_price"] else 0.0
    old_peak = float(pos_row["peak_price"] or entry_usd)
    peak_usd = max(old_peak, float(live_usd))
    stop_mode = str(pos_row["stop_mode"] or "initial")

    if entry_usd <= 0:
        return cur_stop, peak_usd, stop_mode, "[OTO:SL] Koruma Stop-Loss"

    comm_rate = float(acc.get("commission_pct") or 0.1) / 100.0
    auto_on = bool(acc.get("auto_orders_enabled", True))
    raw_be = float(acc.get("breakeven_trigger_pct") or 0.0)
    raw_tr = float(acc.get("trailing_stop_pct") or 0.0)
    sl_pct = float(acc.get("stop_loss_pct") or 2.5)

    # Otomatik Emirler açıkken erken kâr kilidi en geç +%1.0'de, sıkı iz süren en fazla %1.5'te devreye girer
    eff_be = min(raw_be, 1.0) if (auto_on and raw_be > 0) else raw_be
    eff_tr = min(raw_tr, 1.5) if (auto_on and raw_tr > 0) else raw_tr

    gain_pct = ((peak_usd - entry_usd) / entry_usd) * 100.0
    new_stop = cur_stop
    new_mode = stop_mode

    # Komisyonlar (alış + satış) + %0.15 net kâr tamponu = zarara girmeden çıkış tabanı (~+%0.35)
    profit_floor = entry_usd * (1.0 + 2.0 * comm_rate + 0.0015)

    # 1) Erken Kâr Kilidi (kâra geçer geçmez zarara dönmesini engelle)
    if eff_be > 0 and gain_pct >= eff_be:
        if profit_floor > new_stop:
            new_stop = profit_floor
            new_mode = "breakeven"

    # 2) Kademeli Kâr Kilidi (zirve kârının en az %50'sini kilitle)
    if eff_be > 0 and gain_pct >= max(2.0, eff_be * 2.0):
        step_floor = entry_usd * (1.0 + max(0.01, (gain_pct * 0.50) / 100.0))
        if step_floor > new_stop:
            new_stop = step_floor
            new_mode = "profit_lock"

    # 3) Sıkı İz Süren Stop (sert düşüşte kârdayken çık)
    if eff_tr > 0 and gain_pct >= max(1.5, eff_tr):
        tr_price = max(profit_floor, peak_usd * (1.0 - eff_tr / 100.0))
        if tr_price > new_stop:
            new_stop = tr_price
            new_mode = "trailing"

    # Açıklama etiketi
    locked_pct = ((new_stop - entry_usd) / entry_usd * 100.0) if (new_stop > 0 and entry_usd > 0) else -sl_pct
    if new_mode == "trailing":
        sl_note = f"[OTO:SL] İz Süren Kâr Kilidi (+%{max(0.0, locked_pct):.1f} Kâr Korumalı)"
    elif new_mode == "profit_lock":
        sl_note = f"[OTO:SL] Kâr Kilidi (+%{max(0.0, locked_pct):.1f} Kâr Garantili)"
    elif new_mode == "breakeven":
        sl_note = f"[OTO:SL] Erken Kâr Kilidi (+%{max(0.0, locked_pct):.2f} · Zarar Sıfır)"
    else:
        sl_note = f"[OTO:SL] Koruma Stop-Loss (-%{abs(locked_pct):.1f})"

    return new_stop, peak_usd, new_mode, sl_note


_HAS_OPEN_ORDERS_HINT = True


def _execute_buy(
    conn,
    acc: dict,
    symbol: str,
    price_usd: float,
    amount_try: float,
    reason: str,
    signal_score: float | None = None,
    stop_override_usd: float | None = None,
    target_override_usd: float | None = None,
    allow_add: bool = False,
    strict_custom_levels: bool = False,
) -> bool:
    sym = symbol.upper().strip()
    if price_usd <= 0 or amount_try <= 0:
        return False
    # Her alım öncesi güncel nakti veritabanından oku (çoklu sunucu/Turso yarış koruması)
    cash_row = conn.execute("SELECT cash FROM paper_accounts WHERE owner = ?", (acc["owner"],)).fetchone()
    cur_cash_try = float(cash_row["cash"]) if cash_row else float(acc["cash"])
    acc["cash"] = cur_cash_try
    spend_try = min(amount_try, cur_cash_try)
    if spend_try < 250.0:
        return False

    fx_to_try, _curr = _get_asset_fx_to_try(sym)
    comm_rate = float(acc["commission_pct"]) / 100.0
    fee_try = spend_try * comm_rate
    net_try = spend_try - fee_try
    price_try = price_usd * fx_to_try
    qty = net_try / price_try

    if strict_custom_levels:
        stop_price_usd = float(stop_override_usd) if (stop_override_usd and 0 < float(stop_override_usd) < price_usd) else price_usd * (1.0 - float(acc["stop_loss_pct"]) / 100.0)
        target_price_usd = float(target_override_usd) if (target_override_usd and float(target_override_usd) > price_usd) else price_usd * (1.0 + float(acc["take_profit_pct"]) / 100.0)
    else:
        stop_price_usd, target_price_usd = _clamp_levels(
            price_usd, stop_override_usd, target_override_usd,
            float(acc["stop_loss_pct"]), float(acc["take_profit_pct"]),
        )
    now = _now_iso()

    # Atomik benzersiz ekleme: aynı coin başka iş parçacığı/sunucu tarafından açıldıysa hata fırlatmaz
    ins_cur = conn.execute(
        """
        INSERT OR IGNORE INTO paper_positions (
            owner, symbol, quantity, entry_price, cost_usd, fee_paid,
            stop_price, target_price, peak_price, stop_mode, signal_score, reason, opened_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'initial', ?, ?, ?)
        """,
        (acc["owner"], sym, qty, price_usd, spend_try, fee_try, stop_price_usd, target_price_usd, price_usd, signal_score, reason, now),
    )

    if ins_cur.rowcount == 0:
        if not allow_add:
            return False
        existing = conn.execute(
            "SELECT * FROM paper_positions WHERE owner = ? AND symbol = ?",
            (acc["owner"], sym),
        ).fetchone()
        if not existing:
            return False
        upd_cash = conn.execute(
            """
            UPDATE paper_accounts
            SET cash = MAX(0.0, cash - ?), updated_at = ?
            WHERE owner = ? AND cash >= ?
            """,
            (spend_try, now, acc["owner"], max(0.0, spend_try - 1e-6)),
        )
        if upd_cash.rowcount == 0:
            return False
        old_qty = float(existing["quantity"])
        old_entry = float(existing["entry_price"])
        old_cost = float(existing["cost_usd"])
        old_fee = float(existing["fee_paid"] or 0.0)
        new_qty = old_qty + qty
        new_cost = old_cost + spend_try
        new_entry = ((old_qty * old_entry) + (qty * price_usd)) / new_qty if new_qty > 0 else price_usd
        new_stop = float(stop_override_usd) if (strict_custom_levels and stop_override_usd and 0 < float(stop_override_usd) < price_usd) else existing["stop_price"]
        new_target = float(target_override_usd) if (strict_custom_levels and target_override_usd and float(target_override_usd) > price_usd) else existing["target_price"]
        new_peak = max(float(existing["peak_price"] or old_entry), price_usd)
        conn.execute(
            """
            UPDATE paper_positions
            SET quantity = ?, entry_price = ?, cost_usd = ?, fee_paid = ?,
                stop_price = ?, target_price = ?, peak_price = ?, reason = ?
            WHERE id = ? AND owner = ?
            """,
            (new_qty, new_entry, new_cost, old_fee + fee_try, new_stop, new_target, new_peak, reason, existing["id"], acc["owner"]),
        )
    else:
        # Atomik nakit düşümü: eşzamanlı işlemlerde nakit asla çift/eksik yazılmaz
        upd_cur = conn.execute(
            """
            UPDATE paper_accounts
            SET cash = MAX(0.0, cash - ?), updated_at = ?
            WHERE owner = ? AND cash >= ?
            """,
            (spend_try, now, acc["owner"], max(0.0, spend_try - 1e-6)),
        )
        if upd_cur.rowcount == 0:
            conn.execute(
                "DELETE FROM paper_positions WHERE owner = ? AND symbol = ? AND opened_at = ?",
                (acc["owner"], sym, now),
            )
            return False

    conn.execute(
        """
        INSERT INTO paper_trades (
            owner, symbol, side, quantity, price, gross_usd, fee_usd,
            realized_pnl, reason, created_at
        ) VALUES (?, ?, 'BUY', ?, ?, ?, ?, NULL, ?, ?)
        """,
        (acc["owner"], sym, qty, price_usd, spend_try, fee_try, reason, now),
    )
    after_row = conn.execute("SELECT cash FROM paper_accounts WHERE owner = ?", (acc["owner"],)).fetchone()
    acc["cash"] = float(after_row["cash"]) if after_row else max(0.0, cur_cash_try - spend_try)
    global _HAS_OPEN_ORDERS_HINT
    _HAS_OPEN_ORDERS_HINT = True
    return True


def _execute_sell(conn, acc: dict, pos_row, price_usd: float, reason: str, sell_pct: float = 100.0) -> float | None:
    total_qty = float(pos_row["quantity"])
    total_cost = float(pos_row["cost_usd"])
    pct = max(1.0, min(100.0, float(sell_pct or 100.0)))
    is_full = pct >= 99.9
    ratio = 1.0 if is_full else (pct / 100.0)
    qty = total_qty * ratio
    cost_try = total_cost * ratio

    fx_to_try, _curr = _get_asset_fx_to_try(pos_row["symbol"])
    comm_rate = float(acc["commission_pct"]) / 100.0
    gross_try = qty * (price_usd * fx_to_try)
    fee_try = gross_try * comm_rate
    proceeds_try = gross_try - fee_try
    pnl_try = proceeds_try - cost_try
    now = _now_iso()

    if is_full:
        # Atomik pozisyon silme: başka iş parçacığı/sunucu zaten kapattıysa çift satış yapma
        del_cur = conn.execute(
            "DELETE FROM paper_positions WHERE id = ? AND owner = ?",
            (pos_row["id"], acc["owner"]),
        )
        if del_cur.rowcount == 0:
            return None
        # Pozisyon tamamen kapandığı için kalan [OTO] satış emirlerini temizle
        conn.execute(
            "UPDATE paper_orders SET status = 'CANCELED' WHERE owner = ? AND symbol = ? AND side = 'SELL' AND status = 'OPEN' AND note LIKE '[OTO:%'",
            (acc["owner"], pos_row["symbol"]),
        )
    else:
        rem_qty = max(0.0, total_qty - qty)
        rem_cost = max(0.0, total_cost - cost_try)
        upd_cur = conn.execute(
            """
            UPDATE paper_positions
            SET quantity = ?, cost_usd = ?
            WHERE id = ? AND owner = ? AND quantity >= ?
            """,
            (rem_qty, rem_cost, pos_row["id"], acc["owner"], qty * 0.999),
        )
        if upd_cur.rowcount == 0:
            return None

    conn.execute(
        "UPDATE paper_accounts SET cash = cash + ?, updated_at = ? WHERE owner = ?",
        (proceeds_try, now, acc["owner"]),
    )
    trade_reason = reason if is_full else f"{reason} (%{pct:.0f})"
    conn.execute(
        """
        INSERT INTO paper_trades (
            owner, symbol, side, quantity, price, gross_usd, fee_usd,
            realized_pnl, reason, created_at
        ) VALUES (?, ?, 'SELL', ?, ?, ?, ?, ?, ?, ?)
        """,
        (acc["owner"], pos_row["symbol"], qty, price_usd, gross_try, fee_try, pnl_try, trade_reason, now),
    )
    after_row = conn.execute("SELECT cash FROM paper_accounts WHERE owner = ?", (acc["owner"],)).fetchone()
    acc["cash"] = float(after_row["cash"]) if after_row else (float(acc["cash"]) + proceeds_try)
    return pnl_try


def manual_paper_buy(
    owner: str,
    symbol: str,
    amount_try: float,
    stop_price: float | None = None,
    target_price: float | None = None,
) -> tuple[bool, str]:
    raw_sym = (symbol or "").upper().strip()
    if not raw_sym:
        return False, "Bir varlık sembolü gir (örn: BTC, THYAO, GRAM-ALTIN, NVDA)."
    meta = _get_assets_meta_map([raw_sym]).get(raw_sym)
    sym = str(meta["symbol"]).upper() if meta else raw_sym
    curr = str((meta or {}).get("currency") or "USD").upper()
    if amount_try < 250:
        return False, "Minimum alım tutarı 250 ₺ olmalıdır."
    price_native = _get_live_coin_price(sym, max_age_sec=3.0)
    if not price_native or price_native <= 0:
        return False, f"'{sym}' için canlı fiyat bulunamadı."
    if stop_price is not None and (stop_price <= 0 or stop_price >= price_native):
        return False, f"Stop-Loss fiyatı güncel fiyatın ({_fmt_native(price_native, curr)}) altında olmalıdır."
    if target_price is not None and target_price <= price_native:
        return False, f"Hedef (Take-Profit) fiyatı güncel fiyatın ({_fmt_native(price_native, curr)}) üstünde olmalıdır."

    with _PAPER_LOCK:
        acc = ensure_paper_account(owner)
        has_custom = (stop_price is not None) or (target_price is not None)
        sig = None
        da = None
        if not has_custom:
            scan_all = get_latest_coin_scan(action_filter="all", timeframe=acc["timeframe"]).get("items", [])
            sig = next((x for x in scan_all if str(x["symbol"]).upper() in (sym, _canonical_symbol(sym))), None)
            if not sig:
                da = get_asset_analysis(sym) or get_asset_analysis(_canonical_symbol(sym))
        stop_ov = stop_price if stop_price is not None else (sig.get("stop_price") if sig else (da.get("stop_ref") if da else None))
        target_ov = target_price if target_price is not None else (sig.get("target_price") if sig else ((da.get("resistance_high") or da.get("resistance_low")) if da else None))
        sig_score = float(sig["score"]) if (sig and sig.get("score") is not None) else (float(da["score"]) if (da and da.get("score") is not None) else None)
        with get_conn() as conn:
            existing = conn.execute(
                "SELECT id FROM paper_positions WHERE owner = ? AND symbol = ?",
                (acc["owner"], sym),
            ).fetchone()
            if not existing:
                cnt = conn.execute("SELECT COUNT(*) FROM paper_positions WHERE owner = ?", (acc["owner"],)).fetchone()[0]
                if cnt >= int(acc["max_positions"]):
                    return False, f"Maksimum açık pozisyon limitine ({acc['max_positions']}) ulaşıldı."
            lvl_tag = f" ({acc['timeframe']} seviye)" if sig else (" (AI seviye)" if da else "")
            ok = _execute_buy(
                conn, acc, sym, float(price_native), float(amount_try),
                ("Manuel Ek Alım" if existing else "Manuel Piyasa Alımı") + lvl_tag,
                signal_score=sig_score,
                stop_override_usd=stop_ov,
                target_override_usd=target_ov,
                allow_add=True,
                strict_custom_levels=has_custom,
            )
            if not ok:
                return False, "Yetersiz sanal nakit (en az 250 ₺ gerekli)."
        if acc.get("auto_orders_enabled", True):
            try:
                sync_auto_paper_orders(acc["owner"])
            except Exception:
                pass
    verb = "pozisyonuna ekleme yapıldı" if existing else "sanal olarak alındı"
    extra = " · Kademeli TP/SL emirleri otomatik kuruldu." if acc.get("auto_orders_enabled", True) else "."
    return True, f"{sym} {verb} ({amount_try:,.2f} ₺ · {_fmt_native(price_native, curr)}){extra}"


def manual_paper_sell(owner: str, symbol: str, sell_pct: float = 100.0) -> tuple[bool, str]:
    raw_sym = (symbol or "").upper().strip()
    if not raw_sym:
        return False, "Bir varlık sembolü gir (örn: BTC, THYAO, GRAM-ALTIN)."
    meta = _get_assets_meta_map([raw_sym]).get(raw_sym)
    sym = str(meta["symbol"]).upper() if meta else raw_sym
    curr = str((meta or {}).get("currency") or "USD").upper()
    pct = max(5.0, min(100.0, float(sell_pct or 100.0)))
    price_native = _get_live_coin_price(sym, max_age_sec=3.0)
    if not price_native or price_native <= 0:
        return False, f"'{sym}' için canlı fiyat bulunamadı."
    with _PAPER_LOCK:
        acc = ensure_paper_account(owner)
        with get_conn() as conn:
            pos = conn.execute(
                "SELECT * FROM paper_positions WHERE owner = ? AND (UPPER(symbol) = ? OR UPPER(symbol) = ?)",
                (acc["owner"], sym, raw_sym),
            ).fetchone()
            if not pos:
                return False, f"'{sym}' için açık sanal pozisyon bulunamadı."
            pnl_try = _execute_sell(conn, acc, pos, float(price_native), "Manuel Piyasa Satışı", sell_pct=pct)
            if pnl_try is None:
                return False, f"'{sym}' pozisyonu zaten kapatılmış."
    if pct >= 99.9:
        return True, f"{sym} tamamen satıldı (K/Z: {pnl_try:+,.2f} ₺ · {_fmt_native(price_native, curr)})."
    return True, f"{sym} pozisyonunun %{pct:.0f}'i satıldı (K/Z: {pnl_try:+,.2f} ₺ · {_fmt_native(price_native, curr)})."


def _parse_opt_float(val) -> float | None:
    if val is None or val == "":
        return None
    f = float(val)
    return f if f > 0 else None


def place_paper_order(
    owner: str,
    symbol: str,
    side: str,
    order_type: str = "MARKET",
    amount_try: float | None = None,
    target_price: float | None = None,
    sell_pct: float = 100.0,
    stop_price: float | None = None,
    target_tp_price: float | None = None,
    note: str = "",
) -> tuple[bool, str]:
    """
    Birleşik manuel emir girişi:
      - MARKET + BUY / SELL  -> anında piyasa fiyatından gerçekleşir
      - LIMIT  + BUY         -> canlı fiyat <= hedef fiyat olunca otomatik alır
      - STOP   + BUY         -> canlı fiyat >= hedef fiyat olunca (kırılım) otomatik alır
      - LIMIT  + SELL        -> canlı fiyat >= hedef fiyat olunca (kâr al) otomatik satar
      - STOP   + SELL        -> canlı fiyat <= hedef fiyat olunca (zarar kes) otomatik satar
    """
    global _HAS_OPEN_ORDERS_HINT
    raw_sym = (symbol or "").upper().strip()
    sd = (side or "BUY").upper().strip()
    otype = (order_type or "MARKET").upper().strip()
    if sd not in ("BUY", "SELL"):
        return False, "Emir yönü AL (BUY) veya SAT (SELL) olmalıdır."
    if otype not in ("MARKET", "LIMIT", "STOP"):
        return False, "Emir tipi MARKET, LIMIT veya STOP olmalıdır."
    if not raw_sym:
        return False, "Lütfen bir varlık sembolü seç (örn: BTC, THYAO, GRAM-ALTIN, NVDA)."
    meta = _get_assets_meta_map([raw_sym]).get(raw_sym)
    sym = str(meta["symbol"]).upper() if meta else raw_sym
    curr = str((meta or {}).get("currency") or "USD").upper()

    sp = _parse_opt_float(stop_price)
    tp = _parse_opt_float(target_tp_price)
    pct = max(5.0, min(100.0, float(sell_pct or 100.0)))

    if otype == "MARKET":
        if sd == "BUY":
            return manual_paper_buy(owner, sym, float(amount_try or 0), stop_price=sp, target_price=tp)
        return manual_paper_sell(owner, sym, sell_pct=pct)

    # Bekleyen LIMIT veya STOP emir
    tprice = _parse_opt_float(target_price)
    if not tprice or tprice <= 0:
        return False, f"Bekleyen emir için geçerli bir hedef fiyat ({_curr_sym(curr)}) girmelisin."

    live_native = _get_live_coin_price(sym, max_age_sec=3.0)
    if not live_native or live_native <= 0:
        return False, f"'{sym}' için canlı fiyat bulunamadı."

    # Yön doğrulaması (yanlışlıkla anında dolacak ters fiyat engeli)
    if sd == "BUY" and otype == "LIMIT" and tprice >= live_native:
        return False, f"Limit Alım fiyatı güncel fiyatın ({_fmt_native(live_native, curr)}) altında olmalıdır. Hemen almak için 'Piyasa', kırılımda almak için 'Stop' seç."
    if sd == "BUY" and otype == "STOP" and tprice <= live_native:
        return False, f"Stop (Kırılım) Alım fiyatı güncel fiyatın ({_fmt_native(live_native, curr)}) üstünde olmalıdır."
    if sd == "SELL" and otype == "LIMIT" and tprice <= live_native:
        return False, f"Limit Satış fiyatı güncel fiyatın ({_fmt_native(live_native, curr)}) üstünde olmalıdır. Hemen satmak için 'Piyasa', zarar kesmek için 'Stop' seç."
    if sd == "SELL" and otype == "STOP" and tprice >= live_native:
        return False, f"Stop Satış fiyatı güncel fiyatın ({_fmt_native(live_native, curr)}) altında olmalıdır."

    if sd == "BUY":
        amt = float(amount_try or 0)
        if amt < 250:
            return False, "Minimum alım emri tutarı 250 ₺ olmalıdır."
        if sp is not None and sp >= tprice:
            return False, "Özel Stop-Loss, emir alış fiyatından düşük olmalıdır."
        if tp is not None and tp <= tprice:
            return False, "Özel Take-Profit, emir alış fiyatından yüksek olmalıdır."
    else:
        amt = None

    with _PAPER_LOCK:
        acc = ensure_paper_account(owner)
        with get_conn() as conn:
            open_cnt = conn.execute(
                "SELECT COUNT(*) FROM paper_orders WHERE owner = ? AND status = 'OPEN'",
                (acc["owner"],),
            ).fetchone()[0]
            if open_cnt >= 30:
                return False, "En fazla 30 adet bekleyen emir açabilirsin."
            if sd == "BUY":
                if float(acc["cash"]) < 250.0:
                    return False, "Bekleyen alım emri için yeterli sanal nakit yok."
            else:
                pos = conn.execute(
                    "SELECT id FROM paper_positions WHERE owner = ? AND symbol = ?",
                    (acc["owner"], sym),
                ).fetchone()
                if not pos:
                    return False, f"Satış emri vermek için açık '{sym}' pozisyonun olmalıdır."
            now = _now_iso()
            conn.execute(
                """
                INSERT INTO paper_orders (
                    owner, symbol, side, order_type, target_price, amount_try, sell_pct,
                    stop_price, target_tp_price, note, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?)
                """,
                (acc["owner"], sym, sd, otype, tprice, amt, pct, sp, tp, (note or "").strip()[:120], now),
            )
        _HAS_OPEN_ORDERS_HINT = True

    label_map = {
        ("BUY", "LIMIT"): "Limit Alım",
        ("BUY", "STOP"): "Stop Alım",
        ("SELL", "LIMIT"): "Limit Satış",
        ("SELL", "STOP"): "Stop Satış",
    }
    lbl = label_map[(sd, otype)]
    detail = f"{amt:,.0f} ₺" if sd == "BUY" else f"%{pct:.0f}"
    _, curr = _get_asset_fx_to_try(sym)
    t_lbl = _fmt_native(tprice, curr)
    return True, f"{sym} için {lbl} emri kaydedildi (Hedef: {t_lbl} · {detail}). Fiyat ulaşınca otomatik işlenecek."


def cancel_paper_order(owner: str, order_id: int) -> tuple[bool, str]:
    own = (owner or "admin").strip().lower()
    with _PAPER_LOCK:
        with get_conn() as conn:
            cur = conn.execute(
                "UPDATE paper_orders SET status = 'CANCELED' WHERE id = ? AND owner = ? AND status = 'OPEN'",
                (int(order_id), own),
            )
            if cur.rowcount == 0:
                return False, "Emir bulunamadı veya zaten gerçekleşmiş/iptal edilmiş."
    return True, "Bekleyen emir iptal edildi."


def check_paper_orders(owner: str | None = None) -> list[dict]:
    """
    Canlı Binance fiyatlarıyla her ~8 saniyede bir:
      1. Açık pozisyonların zirve fiyatını (peak_price) ve Kâr Kilidi / İz Süren Stop
         seviyesini anlık yukarı taşır; bekleyen [OTO:SL] satış emrini hemen günceller.
      2. Tetiklenen tüm LIMIT/STOP emirlerini (TP1 %50, TP2, Kâr Kilidi Stop, Dip Alım, Manuel)
         otomatik olarak gerçekleştirir (otomatik bot kapalı olsa bile çalışır!).
    """
    global _HAS_OPEN_ORDERS_HINT
    if owner is None and not _HAS_OPEN_ORDERS_HINT:
        return []
    executed: list[dict] = []
    with _PAPER_LOCK:
        with get_conn() as conn:
            if owner is not None:
                own = (owner or "admin").strip().lower()
                c_ord, c_pos = run_queries(conn, [
                    ("SELECT * FROM paper_orders WHERE owner = ? AND status = 'OPEN' ORDER BY id ASC", (own,)),
                    ("SELECT * FROM paper_positions WHERE owner = ?", (own,)),
                ])
                rows = [dict(r) for r in c_ord.fetchall()]
                pos_rows = [dict(p) for p in c_pos.fetchall()]
            else:
                c_ord, c_pos = run_queries(conn, [
                    ("SELECT * FROM paper_orders WHERE status = 'OPEN' ORDER BY id ASC", ()),
                    ("SELECT * FROM paper_positions", ()),
                ])
                rows = [dict(r) for r in c_ord.fetchall()]
                pos_rows = [dict(p) for p in c_pos.fetchall()]
                if not rows and not pos_rows:
                    _HAS_OPEN_ORDERS_HINT = False
                    return []

            if not rows and not pos_rows:
                return []

            syms = list({str(r["symbol"]).upper().strip() for r in rows} | {str(p["symbol"]).upper().strip() for p in pos_rows})
            live_map, _, _ = _get_live_coin_prices(syms, max_age_sec=3.0)
            acc_cache: dict[str, dict] = {}

            def _get_acc(own_u: str) -> dict | None:
                acc = acc_cache.get(own_u)
                if acc is None:
                    arow = conn.execute("SELECT * FROM paper_accounts WHERE owner = ?", (own_u,)).fetchone()
                    if not arow:
                        return None
                    acc = dict(arow)
                    acc["enabled"] = bool(acc["enabled"])
                    acc["auto_orders_enabled"] = bool(acc.get("auto_orders_enabled", 1))
                    acc["currency"] = "TRY"
                    acc["order_size_try"] = float(acc["order_size_usd"])
                    acc_cache[own_u] = acc
                return acc

            # PASS 1: Açık pozisyonların Kâr Kilidi / İz Süren Stop emirlerini ANLIK yukarı taşı!
            sl_order_by_key: dict[tuple[str, str], dict] = {}
            for r in rows:
                if str(r.get("note") or "").startswith("[OTO:SL]"):
                    sl_order_by_key[(str(r["owner"]).strip().lower(), str(r["symbol"]).upper().strip())] = r

            for pos in pos_rows:
                own_u = str(pos["owner"]).strip().lower()
                sym_u = str(pos["symbol"]).upper().strip()
                live_usd = live_map.get(sym_u)
                if not live_usd or live_usd <= 0:
                    continue
                acc = _get_acc(own_u)
                if not acc:
                    continue
                old_stop = float(pos["stop_price"]) if pos.get("stop_price") else 0.0
                old_peak = float(pos["peak_price"] or pos["entry_price"])
                new_stop, new_peak, new_mode, sl_note = _compute_profit_lock_stop(pos, acc, float(live_usd))
                if new_stop > old_stop + 1e-12 or new_peak > old_peak + 1e-12 or new_mode != str(pos.get("stop_mode") or "initial"):
                    conn.execute(
                        "UPDATE paper_positions SET stop_price = ?, peak_price = ?, stop_mode = ? WHERE id = ?",
                        (new_stop, new_peak, new_mode, pos["id"]),
                    )
                    pos["stop_price"] = new_stop
                    pos["peak_price"] = new_peak
                    pos["stop_mode"] = new_mode
                if acc.get("auto_orders_enabled", True) and new_stop > 0:
                    ex_sl = sl_order_by_key.get((own_u, sym_u))
                    if ex_sl is not None:
                        if new_stop > float(ex_sl["target_price"]) + 1e-12 or ex_sl.get("note") != sl_note:
                            conn.execute(
                                "UPDATE paper_orders SET target_price = ?, note = ? WHERE id = ?",
                                (new_stop, sl_note, ex_sl["id"]),
                            )
                            ex_sl["target_price"] = new_stop
                            ex_sl["note"] = sl_note
                    else:
                        now_sl = _now_iso()
                        ins = conn.execute(
                            """
                            INSERT INTO paper_orders (
                                owner, symbol, side, order_type, target_price, amount_try, sell_pct,
                                stop_price, target_tp_price, note, status, created_at
                            ) VALUES (?, ?, 'SELL', 'STOP', ?, NULL, 100.0, NULL, NULL, ?, 'OPEN', ?)
                            """,
                            (own_u, sym_u, new_stop, sl_note, now_sl),
                        )
                        new_ord = {
                            "id": ins.lastrowid,
                            "owner": own_u,
                            "symbol": sym_u,
                            "side": "SELL",
                            "order_type": "STOP",
                            "target_price": new_stop,
                            "amount_try": None,
                            "sell_pct": 100.0,
                            "stop_price": None,
                            "target_tp_price": None,
                            "note": sl_note,
                            "status": "OPEN",
                            "created_at": now_sl,
                        }
                        rows.append(new_ord)
                        sl_order_by_key[(own_u, sym_u)] = new_ord

            # PASS 2: Tüm açık emirlerin tetiklenmesini kontrol et
            for order in rows:
                sym = str(order["symbol"]).upper().strip()
                live_usd = live_map.get(sym)
                if not live_usd or live_usd <= 0:
                    continue
                live_usd = float(live_usd)
                target = float(order["target_price"])
                sd = str(order["side"]).upper()
                otype = str(order["order_type"]).upper()

                triggered = False
                if sd == "BUY" and otype == "LIMIT" and live_usd <= target:
                    triggered = True
                elif sd == "BUY" and otype == "STOP" and live_usd >= target:
                    triggered = True
                elif sd == "SELL" and otype == "LIMIT" and live_usd >= target:
                    triggered = True
                elif sd == "SELL" and otype == "STOP" and live_usd <= target:
                    triggered = True

                if not triggered:
                    continue

                own_u = str(order["owner"]).strip().lower()
                acc = _get_acc(own_u)
                if not acc:
                    continue

                now = _now_iso()
                # Atomik sahiplenme: çift tetiklenmeyi kesin olarak önler
                claim = conn.execute(
                    "UPDATE paper_orders SET status = 'FILLED', filled_price = ?, filled_at = ? WHERE id = ? AND owner = ? AND status = 'OPEN'",
                    (live_usd, now, order["id"], own_u),
                )
                if claim.rowcount == 0:
                    continue

                raw_note = str(order["note"] or "")
                is_oto_tp1 = raw_note.startswith("[OTO:TP1]")
                clean_note = raw_note.split("]", 1)[1].strip() if raw_note.startswith("[OTO:") and "]" in raw_note else ""
                _, curr = _get_asset_fx_to_try(sym)
                target_lbl = _fmt_native(target, curr)

                if sd == "BUY":
                    lbl = clean_note or ("Limit Alım Emri" if otype == "LIMIT" else "Stop Alım Emri")
                    sp = _parse_opt_float(order["stop_price"])
                    tp = _parse_opt_float(order["target_tp_price"])
                    ok = _execute_buy(
                        conn,
                        acc,
                        sym,
                        live_usd,
                        float(order["amount_try"] or acc["order_size_usd"]),
                        f"{lbl} ({target_lbl})",
                        stop_override_usd=sp,
                        target_override_usd=tp,
                        allow_add=True,
                        strict_custom_levels=(sp is not None or tp is not None),
                    )
                    if ok:
                        executed.append({"id": order["id"], "owner": own_u, "symbol": sym, "side": "BUY", "price": live_usd})
                    else:
                        conn.execute(
                            "UPDATE paper_orders SET status = 'FAILED', note = ? WHERE id = ?",
                            ("Tetiklendi ancak yeterli sanal nakit yoktu.", order["id"]),
                        )
                else:
                    lbl = clean_note or ("Limit Satış Emri" if otype == "LIMIT" else "Stop Satış Emri")
                    pos = conn.execute(
                        "SELECT * FROM paper_positions WHERE owner = ? AND symbol = ?",
                        (own_u, sym),
                    ).fetchone()
                    if not pos:
                        conn.execute(
                            "UPDATE paper_orders SET status = 'FAILED', note = ? WHERE id = ?",
                            ("Tetiklendi ancak açık pozisyon bulunamadı.", order["id"]),
                        )
                        continue
                    pnl = _execute_sell(conn, acc, pos, live_usd, f"{lbl} ({target_lbl})", sell_pct=float(order["sell_pct"] or 100.0))
                    if pnl is not None:
                        executed.append({"id": order["id"], "owner": own_u, "symbol": sym, "side": "SELL", "price": live_usd, "pnl_try": round(pnl, 2)})
                        # 1. Kademe Kâr Al (%50) gerçekleşince kalan yarının stopunu hemen KÂR KİLİDİNE çek!
                        if is_oto_tp1:
                            rem_pos = conn.execute(
                                "SELECT * FROM paper_positions WHERE owner = ? AND symbol = ?",
                                (own_u, sym),
                            ).fetchone()
                            if rem_pos:
                                entry_u = float(rem_pos["entry_price"])
                                comm_r = float(acc.get("commission_pct") or 0.1) / 100.0
                                min_floor = entry_u * (1.0 + 2.0 * comm_r + 0.0015)
                                # TP1 kârının en az %55'ini kalan yarısında da kilitle!
                                tp1_lock = max(min_floor, entry_u + max(0.0, live_usd - entry_u) * 0.55)
                                cur_sl = float(rem_pos["stop_price"] or 0.0)
                                if tp1_lock > cur_sl:
                                    lock_pct = ((tp1_lock - entry_u) / entry_u * 100.0) if entry_u > 0 else 0.35
                                    lock_note = f"[OTO:SL] TP1 Sonrası Kâr Kilidi (+%{lock_pct:.1f} Kâr Garantili)"
                                    conn.execute(
                                        "UPDATE paper_positions SET stop_price = ?, stop_mode = 'profit_lock' WHERE id = ?",
                                        (tp1_lock, rem_pos["id"]),
                                    )
                                    conn.execute(
                                        "UPDATE paper_orders SET target_price = ?, note = ? WHERE owner = ? AND symbol = ? AND status = 'OPEN' AND note LIKE '[OTO:SL]%'",
                                        (tp1_lock, lock_note, own_u, sym),
                                    )
                    else:
                        conn.execute(
                            "UPDATE paper_orders SET status = 'FAILED', note = ? WHERE id = ?",
                            ("Tetiklendi ancak pozisyon kapatılamadı.", order["id"]),
                        )

            if owner is None:
                c_ro, c_rp = run_queries(conn, [
                    ("SELECT COUNT(*) FROM paper_orders WHERE status = 'OPEN'", ()),
                    ("SELECT COUNT(*) FROM paper_positions", ()),
                ])
                _HAS_OPEN_ORDERS_HINT = (c_ro.fetchone()[0] + c_rp.fetchone()[0]) > 0

        # Yeni alım emri dolduysa, açılan pozisyonlara otomatik TP1/TP2/SL kademeli koruma emirlerini hemen kur
        bought_owners = {ev["owner"] for ev in executed if ev.get("side") == "BUY"}
        for own_u in bought_owners:
            acc = acc_cache.get(own_u) or ensure_paper_account(own_u)
            if acc.get("auto_orders_enabled", True):
                try:
                    sync_auto_paper_orders(own_u)
                except Exception:
                    pass
    return executed


def _get_bot_scan_candidates(tf: str, bot_scope: str = "all") -> list[dict]:
    """
    Bot kapsamına göre aday listesi üretir:
      - 'coin': yalnızca 40 Binance kripto taraması (1h / 1d)
      - 'all':  kripto taraması + BIST, Yabancı Hisse, Altın, Döviz günlük teknik analizi
    """
    scope = str(bot_scope or "all").lower().strip()
    out: list[dict] = []
    seen: set[str] = set()

    coin_items = get_latest_coin_scan(action_filter="all", timeframe=tf).get("items", []) or []
    for item in coin_items:
        sym = str(item.get("symbol") or "").upper().strip()
        if not sym or sym in seen:
            continue
        seen.add(sym)
        row = dict(item)
        row["symbol"] = sym
        row["category"] = "coin"
        row["currency"] = "USD"
        row["timeframe"] = str(row.get("timeframe") or tf)
        out.append(row)

    if scope != "all":
        return out

    try:
        da_items = query_analysis(category="all", signal_filter="all", sort_by="score", sort_dir="desc").get("items", []) or []
    except Exception:
        da_items = []

    for a in da_items:
        sym = str(a.get("symbol") or "").upper().strip()
        if not sym or sym in seen:
            continue
        acat = str(a.get("primary_category") or "").lower()
        curr = str(a.get("currency") or "TRY").upper()
        if acat == "coin" or curr == "PTS":
            continue
        price = float(a.get("price") or 0.0)
        if price <= 0:
            continue
        sc = float(a.get("score") or 50.0)
        rsi = float(a["rsi14"]) if a.get("rsi14") is not None else None
        sma20 = float(a["sma20"]) if a.get("sma20") is not None else None
        sig_key = str(a.get("signal_key") or "").lower()

        if sc >= 68.0 and (rsi is None or rsi < 66.0) and (sma20 is None or price >= sma20 * 0.992):
            action = "buy"
        elif sc >= 58.0 and (rsi is None or rsi < 66.0):
            action = "buy_watch"
        elif sc <= 34.0 or (sig_key == "caution" and sc <= 38.0):
            action = "sell"
        else:
            action = "wait"

        stop_ref = float(a["stop_ref"]) if a.get("stop_ref") and float(a["stop_ref"]) > 0 else None
        if stop_ref is not None and stop_ref >= price:
            stop_ref = None
        res_hi = a.get("resistance_high") or a.get("resistance_low")
        target_p = float(res_hi) if res_hi and float(res_hi) > price else None

        seen.add(sym)
        out.append({
            "symbol": sym,
            "name": a.get("name") or sym,
            "category": "yabanci" if acat.startswith("yb_") else acat,
            "currency": curr,
            "timeframe": "1d",
            "price": price,
            "action": action,
            "score": sc,
            "rsi14": rsi,
            "ema20": sma20,
            "supertrend_dir": 1 if sc >= 55.0 else -1,
            "macd_hist": 1.0 if sc >= 55.0 else -1.0,
            "stop_price": stop_ref,
            "target_price": target_p,
            "reasons": a.get("summary_tr") or a.get("signal") or "",
        })

    return out


def sync_auto_paper_orders(
    owner: str,
    conn=None,
    acc: dict | None = None,
    scan_all: list | None = None,
    live_map: dict | None = None,
    today_loss_breached: bool = False,
) -> dict:
    """
    Otomatik risk azaltıcı & kâr kilitleyici emir motoru:
      1. Açık her pozisyon için:
         - [OTO:TP1] 1. Kademe Kâr Al (hedef yolun %60'ında %50 sat -> örn: 3 -> 8 hedefte 6'da yarısını sat)
         - [OTO:TP2] 2. Kademe Ana Hedef (kalan %100'ü ana hedefte kârla kapat)
         - [OTO:SL]  Kâr Kilidi / İz Süren Stop (+%1 kârdan itibaren zarara dönmesini engelleyerek yukarı taşınır)
      2. Otomatik bot açıksa ve boş nakit/slot varsa:
         - [OTO:DIP] Güçlü sinyalli varlıklarda geri çekilmeye (-%1.5 .. -%3) otomatik Limit Alım emri hazırlar
           ve sinyali bozulan/uzaklaşan eski dip emirlerini iptal eder.
      3. Kullanıcının kendi manuel emirlerine ASLA dokunmaz.
    """
    global _HAS_OPEN_ORDERS_HINT
    own = (owner or "admin").strip().lower()
    stats = {"created": 0, "updated": 0, "canceled": 0}

    with _PAPER_LOCK:
        if acc is None:
            if conn is None:
                acc = ensure_paper_account(own)
            else:
                arow = conn.execute("SELECT * FROM paper_accounts WHERE owner = ?", (own,)).fetchone()
                if not arow:
                    return stats
                acc = dict(arow)
                acc["enabled"] = bool(acc["enabled"])
                acc["auto_orders_enabled"] = bool(acc.get("auto_orders_enabled", 1))
                raw_scope = str(acc.get("bot_scope") or "all").lower().strip()
                acc["bot_scope"] = raw_scope if raw_scope in ("all", "coin") else "all"
                acc["currency"] = "TRY"
                acc["order_size_try"] = float(acc["order_size_usd"])
        if not acc.get("auto_orders_enabled", True):
            return stats

        own_conn_ctx = None
        if conn is None:
            own_conn_ctx = get_conn()
            conn = own_conn_ctx.__enter__()

        try:
            positions = conn.execute("SELECT * FROM paper_positions WHERE owner = ?", (own,)).fetchall()
            open_orders = conn.execute(
                "SELECT * FROM paper_orders WHERE owner = ? AND status = 'OPEN' ORDER BY id ASC",
                (own,),
            ).fetchall()

            pos_map = {str(p["symbol"]).upper().strip(): p for p in positions}
            tf = acc["timeframe"]
            bot_scope = str(acc.get("bot_scope") or "all").lower()
            if scan_all is None and acc["enabled"]:
                scan_all = _get_bot_scan_candidates(tf, bot_scope)
            scan_all = scan_all or []
            sig_map = {str(x["symbol"]).upper().strip(): x for x in scan_all}

            need_syms = set(pos_map.keys())
            for o in open_orders:
                need_syms.add(str(o["symbol"]).upper().strip())
            if acc["enabled"] and not today_loss_breached:
                for cand in scan_all:
                    if cand.get("action") in ("buy", "buy_watch") and float(cand.get("score") or 0) >= 52:
                        need_syms.add(str(cand["symbol"]).upper().strip())

            if live_map is None:
                live_map, _, _ = _get_live_coin_prices(list(need_syms), max_age_sec=3.0)
            else:
                missing = [s for s in need_syms if s not in live_map]
                if missing:
                    extra, _, _ = _get_live_coin_prices(missing, max_age_sec=3.0)
                    live_map = {**live_map, **extra}

            # Mevcut [OTO:*] emirlerini sınıflandır
            oto_by_tag: dict[tuple[str, str], dict] = {}
            open_buy_syms: set[str] = set()
            open_dip_orders: list[dict] = []
            reserved_buy_try = 0.0

            for o in open_orders:
                sym_u = str(o["symbol"]).upper().strip()
                note = str(o["note"] or "")
                side_u = str(o["side"]).upper()
                if side_u == "BUY":
                    open_buy_syms.add(sym_u)
                    reserved_buy_try += float(o["amount_try"] or 0.0)
                tag = None
                for t in ("[OTO:TP1]", "[OTO:TP2]", "[OTO:SL]", "[OTO:DIP]"):
                    if note.startswith(t):
                        tag = t
                        break
                if not tag:
                    continue

                # 1) Yetim [OTO] satış emri (pozisyon artık yok) -> iptal et
                if tag in ("[OTO:TP1]", "[OTO:TP2]", "[OTO:SL]") and sym_u not in pos_map:
                    conn.execute("UPDATE paper_orders SET status = 'CANCELED' WHERE id = ?", (o["id"],))
                    stats["canceled"] += 1
                    continue

                # 2) [OTO:DIP] emri için pozisyon zaten açılmışsa veya sinyal bozulduysa veya fiyat çok uzaklaştıysa iptal et
                if tag == "[OTO:DIP]":
                    live_u = float(live_map.get(sym_u) or 0.0)
                    sig = sig_map.get(sym_u)
                    bad_sig = sig is not None and sig.get("action") in ("sell", "caution")
                    too_far = live_u > 0 and ((live_u - float(o["target_price"])) / live_u * 100.0) > 7.5
                    if sym_u in pos_map or not acc["enabled"] or today_loss_breached or bad_sig or too_far:
                        conn.execute("UPDATE paper_orders SET status = 'CANCELED' WHERE id = ?", (o["id"],))
                        stats["canceled"] += 1
                        reserved_buy_try = max(0.0, reserved_buy_try - float(o["amount_try"] or 0.0))
                        open_buy_syms.discard(sym_u)
                        continue
                    open_dip_orders.append(dict(o))

                oto_by_tag[(sym_u, tag)] = dict(o)

            now = _now_iso()
            sl_pct = float(acc.get("stop_loss_pct") or 2.5)
            tp_pct = float(acc.get("take_profit_pct") or 8.0)

            # 3) Her açık pozisyon için Kademeli TP1 (%50 @ yolun %60'ı), Ana Hedef TP2 (%100 kalan) ve Kâr Kilidi Stop (SL)
            for sym_u, pos in pos_map.items():
                entry_u = float(pos["entry_price"])
                live_u = float(live_map.get(sym_u) or entry_u)
                target_u = float(pos["target_price"]) if pos["target_price"] else entry_u * (1.0 + tp_pct / 100.0)

                old_stop = float(pos["stop_price"]) if pos["stop_price"] else 0.0
                old_peak = float(pos["peak_price"] or entry_u)
                stop_u, new_peak, stop_mode, sl_note = _compute_profit_lock_stop(pos, acc, live_u)
                if stop_u <= 0:
                    stop_u = entry_u * (1.0 - sl_pct / 100.0)
                if stop_u > old_stop + 1e-12 or new_peak > old_peak + 1e-12 or stop_mode != str(pos["stop_mode"] or "initial"):
                    conn.execute(
                        "UPDATE paper_positions SET stop_price = ?, peak_price = ?, stop_mode = ? WHERE id = ?",
                        (stop_u, new_peak, stop_mode, pos["id"]),
                    )

                # TP1: Hedef yolun %60'ında yarısını (%50) kârla sat -> örn: 3 -> 8 hedefte 6'da yarısını sat & stopu kâr kilidine çek
                tp1_u = entry_u + (target_u - entry_u) * 0.60
                tp1_pct = ((tp1_u - entry_u) / entry_u * 100.0) if entry_u > 0 else (tp_pct * 0.60)
                already_tp1 = conn.execute(
                    "SELECT 1 FROM paper_orders WHERE owner = ? AND symbol = ? AND status = 'FILLED' AND note LIKE '[OTO:TP1]%' AND filled_at >= ? LIMIT 1",
                    (own, sym_u, str(pos["opened_at"] or "")),
                ).fetchone()
                if not already_tp1 and tp1_u > max(entry_u * 1.006, live_u * 1.002) and tp1_u < target_u * 0.994:
                    ex_tp1 = oto_by_tag.get((sym_u, "[OTO:TP1]"))
                    tp1_note = f"[OTO:TP1] 1. Kademe Kâr Al (+%{tp1_pct:.1f} · %50 Sat & Kâr Kilidi)"
                    if ex_tp1 is None:
                        conn.execute(
                            """
                            INSERT INTO paper_orders (
                                owner, symbol, side, order_type, target_price, amount_try, sell_pct,
                                stop_price, target_tp_price, note, status, created_at
                            ) VALUES (?, ?, 'SELL', 'LIMIT', ?, NULL, 50.0, NULL, NULL, ?, 'OPEN', ?)
                            """,
                            (own, sym_u, tp1_u, tp1_note, now),
                        )
                        stats["created"] += 1
                    elif abs(float(ex_tp1["target_price"]) - tp1_u) / tp1_u > 0.005:
                        conn.execute(
                            "UPDATE paper_orders SET target_price = ?, note = ? WHERE id = ?",
                            (tp1_u, tp1_note, ex_tp1["id"]),
                        )
                        stats["updated"] += 1

                # TP2: Ana hedef (kalan %100'ü sat)
                tp2_pct = ((target_u - entry_u) / entry_u * 100.0) if entry_u > 0 else tp_pct
                if target_u > max(entry_u * 1.008, live_u * 1.002):
                    ex_tp2 = oto_by_tag.get((sym_u, "[OTO:TP2]"))
                    tp2_note = f"[OTO:TP2] 2. Kademe Ana Hedef (+%{tp2_pct:.1f} · Kalan %100)"
                    if ex_tp2 is None:
                        conn.execute(
                            """
                            INSERT INTO paper_orders (
                                owner, symbol, side, order_type, target_price, amount_try, sell_pct,
                                stop_price, target_tp_price, note, status, created_at
                            ) VALUES (?, ?, 'SELL', 'LIMIT', ?, NULL, 100.0, NULL, NULL, ?, 'OPEN', ?)
                            """,
                            (own, sym_u, target_u, tp2_note, now),
                        )
                        stats["created"] += 1
                    elif abs(float(ex_tp2["target_price"]) - target_u) / target_u > 0.005:
                        conn.execute(
                            "UPDATE paper_orders SET target_price = ?, note = ? WHERE id = ?",
                            (target_u, tp2_note, ex_tp2["id"]),
                        )
                        stats["updated"] += 1

                # SL: Kâr Kilidi / İz Süren Koruma Stopu
                if 0 < stop_u < live_u * 0.999:
                    ex_sl = oto_by_tag.get((sym_u, "[OTO:SL]"))
                    if ex_sl is None:
                        conn.execute(
                            """
                            INSERT INTO paper_orders (
                                owner, symbol, side, order_type, target_price, amount_try, sell_pct,
                                stop_price, target_tp_price, note, status, created_at
                            ) VALUES (?, ?, 'SELL', 'STOP', ?, NULL, 100.0, NULL, NULL, ?, 'OPEN', ?)
                            """,
                            (own, sym_u, stop_u, sl_note, now),
                        )
                        stats["created"] += 1
                    elif abs(float(ex_sl["target_price"]) - stop_u) / max(stop_u, 1e-9) > 0.001 or ex_sl["note"] != sl_note:
                        conn.execute(
                            "UPDATE paper_orders SET target_price = ?, note = ? WHERE id = ?",
                            (stop_u, sl_note, ex_sl["id"]),
                        )
                        stats["updated"] += 1

            # 4) Otomatik bot aktifse, güçlü adaylara düşük riskli Geri Çekilme (Dip) Limit Alım emri hazırla
            if acc["enabled"] and not today_loss_breached and scan_all:
                cash_row = conn.execute("SELECT cash FROM paper_accounts WHERE owner = ?", (own,)).fetchone()
                cur_cash = float(cash_row["cash"]) if cash_row else float(acc["cash"])
                free_cash = max(0.0, cur_cash - reserved_buy_try)
                max_pos = int(acc.get("max_positions") or 5)
                slots_left = max(0, max_pos - len(pos_map) - len(open_dip_orders))
                order_sz = float(acc.get("order_size_usd") or 15000.0)
                dip_pct_base = max(1.2, min(3.0, sl_pct * 0.5))

                if slots_left > 0 and free_cash >= 250.0:
                    cands = sorted(
                        [
                            c for c in scan_all
                            if c.get("action") in ("buy", "buy_watch")
                            and float(c.get("score") or 0) >= 52
                            and str(c["symbol"]).upper().strip() not in pos_map
                            and str(c["symbol"]).upper().strip() not in open_buy_syms
                        ],
                        key=lambda x: (1 if x.get("action") == "buy" else 0, float(x.get("score") or 0)),
                        reverse=True,
                    )
                    for cand in cands:
                        if slots_left <= 0 or free_cash < 250.0:
                            break
                        sym_u = str(cand["symbol"]).upper().strip()
                        live_u = float(live_map.get(sym_u) or 0.0)
                        if live_u <= 0:
                            continue
                        is_strong = cand.get("action") == "buy"
                        dip_pct = dip_pct_base if is_strong else min(3.5, dip_pct_base + 0.7)
                        dip_price = live_u * (1.0 - dip_pct / 100.0)
                        # Risk azaltıcı pozisyon boyutlandırma: güçlü sinyalde %85, izleme sinyalde %65 tutar
                        alloc = min(order_sz * (0.85 if is_strong else 0.65), free_cash)
                        if alloc < 250.0:
                            continue
                        alloc = round(alloc, 2)
                        sl_p = dip_price * (1.0 - sl_pct / 100.0)
                        tp_p = dip_price * (1.0 + tp_pct / 100.0)
                        sc = float(cand.get("score") or 0)
                        dip_note = f"[OTO:DIP] Geri Çekilme Alımı (-%{dip_pct:.1f} · Skor {sc:.0f})"
                        conn.execute(
                            """
                            INSERT INTO paper_orders (
                                owner, symbol, side, order_type, target_price, amount_try, sell_pct,
                                stop_price, target_tp_price, note, status, created_at
                            ) VALUES (?, ?, 'BUY', 'LIMIT', ?, ?, 100.0, ?, ?, ?, 'OPEN', ?)
                            """,
                            (own, sym_u, dip_price, alloc, sl_p, tp_p, dip_note, now),
                        )
                        open_buy_syms.add(sym_u)
                        free_cash -= alloc
                        slots_left -= 1
                        stats["created"] += 1

            if stats["created"] > 0 or stats["updated"] > 0:
                _HAS_OPEN_ORDERS_HINT = True
        finally:
            if own_conn_ctx is not None:
                own_conn_ctx.__exit__(None, None, None)

    return stats


def check_paper_orders_for_all_users() -> int:
    try:
        return len(check_paper_orders(owner=None))
    except Exception:
        return 0


def _passes_smart_entry_filter(cand: dict, live_usd: float, owner: str) -> tuple[bool, str]:
    """
    Düşen Bıçağı Tutmama & FOMO Engelleme (Dönüş Onayı Giriş Filtresi):
      - Son 30 dk içinde stop-loss veya zaman stopu ile kapanan coini hemen geri almaz.
      - RSI >= 68 (aşırı şişmiş tepe) ise almaz.
      - Supertrend aşağı, MACD histogram eksi veya fiyat EMA20'nin altındaysa almaz.
      - Canlı fiyat tarama fiyatından +%2.2'den fazla kaçtıysa (kovalamama) veya -%1.5'ten fazla
        düştüyse (anlık kırılım/çöküş) almaz.
    """
    sym = str(cand.get("symbol") or "").upper().strip()
    now_ts = time.time()
    cool_until = _RECENT_STOP_COOLDOWN.get((owner, sym), 0.0)
    if cool_until > now_ts:
        rem = int((cool_until - now_ts) / 60) + 1
        return False, f"Soğuma süresi ({rem} dk)"

    rsi = cand.get("rsi14")
    if rsi is not None and float(rsi) >= 68.0:
        return False, f"Aşırı alım/FOMO (RSI {float(rsi):.1f})"

    st_dir = cand.get("supertrend_dir")
    if st_dir is not None and int(st_dir) < 0:
        return False, "Supertrend düşüşte"

    macd_h = cand.get("macd_hist")
    if macd_h is not None and float(macd_h) < 0:
        return False, "MACD momentum negatif"

    ema20 = cand.get("ema20")
    if ema20 is not None and float(ema20) > 0 and live_usd < float(ema20) * 0.992:
        return False, "Fiyat EMA20 altında"

    scan_price = float(cand.get("price") or 0.0)
    if scan_price > 0 and live_usd > 0:
        drift_pct = (live_usd - scan_price) / scan_price * 100.0
        if drift_pct > 2.2:
            return False, f"Fiyat kaçtı (+%{drift_pct:.1f})"
        if drift_pct < -1.5:
            return False, f"Anlık sert düşüş (%{drift_pct:.1f})"

    return True, "Onaylı"


def _is_time_stopped(pos, acc: dict, live_usd: float) -> tuple[bool, int]:
    """
    Zaman Stopu (Ölü Pozisyon Koruması):
    Pozisyon belirlenen süre (örn. 60 dk) boyunca hiç kâr kilidine geçemediyse
    ve hâlâ maliyetin altındaysa sermayeyi bağlamadan küçük zararla kapatır.
    """
    tstop_min = int(acc.get("time_stop_min") or 0)
    if tstop_min <= 0:
        return False, 0
    if str(pos["stop_mode"] or "initial") != "initial":
        return False, 0
    entry_usd = float(pos["entry_price"] or 0.0)
    if entry_usd <= 0 or live_usd <= 0:
        return False, 0
    peak_usd = max(float(pos["peak_price"] or entry_usd), live_usd)
    # Pozisyon en az +%0.6 kârı gördüyse veya şu an maliyete çok yakınsa/kârdaysa kapatma
    if peak_usd >= entry_usd * 1.006 or live_usd >= entry_usd * 0.998:
        return False, 0
    opened_raw = str(pos["opened_at"] or "").strip()
    if not opened_raw:
        return False, 0
    try:
        opened_dt = datetime.fromisoformat(opened_raw.replace("Z", "+00:00"))
        if opened_dt.tzinfo is None:
            opened_dt = opened_dt.replace(tzinfo=timezone.utc)
        elapsed_min = int((datetime.now(timezone.utc) - opened_dt).total_seconds() // 60)
    except Exception:
        return False, 0
    return (elapsed_min >= tstop_min), elapsed_min


def _try_smart_dca_add(conn, acc: dict, pos, sig: dict | None, live_usd: float) -> bool:
    """
    2 Parçalı Akıllı Kademeli Giriş (Sadece 1 Kez Destek Eklemesi):
    İlk girişte bütçenin %60'ıyla alınan coin destek bandına (-%1.15 ile -%2.15 arası)
    çekilirse ve stopa çarpmadıysa + SATILIR sinyali yoksa kalan %40 ile TEK SEFERLİK
    destek alımı yaparak maliyeti aşağı çeker.
    """
    if not acc.get("dca_enabled", True):
        return False
    if int(pos["dca_stage"] or 0) >= 1:
        return False
    if str(pos["stop_mode"] or "initial") != "initial":
        return False
    entry_usd = float(pos["entry_price"] or 0.0)
    stop_usd = float(pos["stop_price"] or 0.0)
    if entry_usd <= 0 or live_usd <= 0:
        return False
    # Stop seviyesine çok yaklaştıysa asla ekleme yapma
    if stop_usd > 0 and live_usd <= stop_usd * 1.0035:
        return False
    drop_pct = (entry_usd - live_usd) / entry_usd * 100.0
    if drop_pct < 1.15 or drop_pct > 2.15:
        return False
    # Satış sinyali veya aşırı şişmiş RSI varsa ekleme yapma
    if sig:
        if sig.get("action") == "sell":
            return False
        if sig.get("rsi14") is not None and float(sig["rsi14"]) >= 62.0:
            return False

    add_try = max(250.0, float(acc["order_size_usd"]) * 0.40)
    if float(acc["cash"]) < 250.0:
        return False

    ok = _execute_buy(
        conn,
        acc,
        pos["symbol"],
        live_usd,
        add_try,
        f"[OTO:DCA] 2. Kademe Destek Alımı (-%{drop_pct:.1f})",
        signal_score=float(sig.get("score")) if (sig and sig.get("score") is not None) else pos["signal_score"],
        allow_add=True,
    )
    if ok:
        # Yeni ortalama maliyete göre stop-loss sınırını koru (asla gevşetme)
        new_row = conn.execute("SELECT * FROM paper_positions WHERE id = ?", (pos["id"],)).fetchone()
        if new_row:
            new_entry = float(new_row["entry_price"] or live_usd)
            sl_cap = new_entry * (1.0 - float(acc["stop_loss_pct"]) / 100.0)
            safe_stop = max(float(new_row["stop_price"] or 0.0), sl_cap)
            safe_stop = min(safe_stop, live_usd * 0.992)
            conn.execute(
                "UPDATE paper_positions SET dca_stage = 1, stop_price = ? WHERE id = ?",
                (safe_stop, pos["id"]),
            )
    return ok


def run_paper_cycle(owner: str, force: bool = False) -> dict:
    """
    Pro Otomatik Sanal İşlem Turu:
      1. Kâr Kilidi (Başabaş/Trailing), Stop-Loss, Take-Profit, SATILIR ve Zaman Stopu ile çıkışları yönetir.
      2. 2 Parçalı Akıllı Destek Eklemesi (DCA — en fazla 1 kez) kontrol eder.
      3. Kill-switch aşılmadıysa Düşen Bıçak / FOMO filtresinden geçen en yüksek skorlu ALINIR coinlerini açar.
      4. Gerçekleşen kritik bot işlemlerini canlı bildirim kuyruğuna iletir.
    """
    with _PAPER_LOCK:
        acc = ensure_paper_account(owner)
        if not force and not acc["enabled"]:
            return {"skipped": True, "reason": "Bot kapalı"}

        tf = acc["timeframe"]
        bot_scope = str(acc.get("bot_scope") or "all").lower()
        scan_all = _get_bot_scan_candidates(tf, bot_scope)
        sig_map = {str(x["symbol"]).upper().strip(): x for x in scan_all}
        today_prefix = _now_iso()[:10]
        opened = []
        closed = []
        dca_added = []
        filtered_out = 0
        note_parts = []
        notify_on = bool(acc.get("notify_opportunities", True))
        filled_orders = check_paper_orders(acc["owner"])
        if filled_orders:
            note_parts.append(f"{len(filled_orders)} bekleyen emir gerçekleşti")
            acc = ensure_paper_account(owner)

        with get_conn() as conn:
            positions = conn.execute("SELECT * FROM paper_positions WHERE owner = ?", (acc["owner"],)).fetchall()
            need_syms = [pos["symbol"] for pos in positions] + [
                x["symbol"] for x in scan_all if x.get("action") == "buy"
            ]
            live_map, _, _ = _get_live_coin_prices(need_syms, max_age_sec=3.0)
            raised_stops = 0

            for pos in positions:
                sym = pos["symbol"]
                price_usd = live_map.get(sym.upper()) or _get_live_coin_price(sym, max_age_sec=3.0)
                if not price_usd or price_usd <= 0:
                    continue
                price_usd = float(price_usd)
                cur_stop = float(pos["stop_price"]) if pos["stop_price"] else 0.0
                old_peak = float(pos["peak_price"] or pos["entry_price"])
                new_stop, peak_usd, new_mode, _ = _compute_profit_lock_stop(pos, acc, price_usd)

                if new_stop > cur_stop + 1e-12 or peak_usd > old_peak + 1e-12 or new_mode != str(pos["stop_mode"] or "initial"):
                    conn.execute(
                        "UPDATE paper_positions SET stop_price = ?, peak_price = ?, stop_mode = ? WHERE id = ?",
                        (new_stop, peak_usd, new_mode, pos["id"]),
                    )
                    if new_stop > cur_stop + 1e-12:
                        raised_stops += 1

                sig = sig_map.get(sym.upper())
                sig_tf = str((sig or {}).get("timeframe") or tf)
                sell_reason = None
                is_loss_stop = False
                if new_stop > 0 and price_usd <= new_stop:
                    if new_mode == "trailing":
                        sell_reason = "İz Süren Kâr Kilidi (Trailing)"
                    elif new_mode == "profit_lock":
                        sell_reason = "Kâr Kilidi Stop (Kâr Korumalı)"
                    elif new_mode == "breakeven":
                        sell_reason = "Erken Kâr Kilidi (Zarar Sıfır)"
                    else:
                        sell_reason = "Stop-Loss"
                        is_loss_stop = True
                elif pos["target_price"] and price_usd >= float(pos["target_price"]):
                    sell_reason = "Take-Profit"
                elif sig and sig.get("action") == "sell":
                    sell_reason = f"SATILIR sinyali ({sig_tf})"
                else:
                    tstop_hit, elapsed_min = _is_time_stopped(pos, acc, price_usd)
                    if tstop_hit:
                        sell_reason = f"Zaman Stopu ({elapsed_min} dk kâra geçmedi)"
                        is_loss_stop = True

                if sell_reason:
                    pnl_try = _execute_sell(conn, acc, pos, price_usd, sell_reason)
                    if pnl_try is not None:
                        closed.append({"symbol": sym, "reason": sell_reason, "pnl_try": round(pnl_try, 2)})
                        if is_loss_stop:
                            _RECENT_STOP_COOLDOWN[(acc["owner"], sym.upper())] = time.time() + _STOP_COOLDOWN_SEC
                        if notify_on:
                            _, sym_curr = _get_asset_fx_to_try(sym)
                            px_lbl = _fmt_native(price_usd, sym_curr)
                            sign_txt = f"+{pnl_try:,.0f} ₺" if pnl_try >= 0 else f"{pnl_try:,.0f} ₺"
                            push_custom_alert(
                                title=f"Bot Satış: {sym}",
                                message=f"{sell_reason} · {px_lbl} · Net: {sign_txt}",
                                symbol=sym,
                                price=price_usd,
                                kind="bot",
                            )
                else:
                    # 2 Parçalı Akıllı Destek Eklemesi (en fazla 1 kez)
                    if _try_smart_dca_add(conn, acc, pos, sig, price_usd):
                        dca_added.append({"symbol": sym, "price_usd": round(price_usd, 6)})
                        if notify_on:
                            _, sym_curr = _get_asset_fx_to_try(sym)
                            px_lbl = _fmt_native(price_usd, sym_curr)
                            push_custom_alert(
                                title=f"2. Kademe Destek Alımı: {sym}",
                                message=f"Destek bölgesinde ortalama düşürüldü · {px_lbl}",
                                symbol=sym,
                                price=price_usd,
                                kind="bot",
                            )

            row_loss = conn.execute(
                """
                SELECT COALESCE(SUM(realized_pnl), 0) AS today_pnl
                FROM paper_trades
                WHERE owner = ? AND side = 'SELL' AND substr(created_at, 1, 10) = ?
                """,
                (acc["owner"], today_prefix),
            ).fetchone()
            today_pnl = float(row_loss["today_pnl"] or 0.0)
            max_daily_loss = -abs(float(acc["initial_cash"]) * float(acc["daily_loss_limit_pct"]) / 100.0)

            if today_pnl <= max_daily_loss:
                note_parts.append(f"Kill-Switch aktif (günlük K/Z {today_pnl:+,.2f} ₺)")
            else:
                open_rows = conn.execute("SELECT symbol FROM paper_positions WHERE owner = ?", (acc["owner"],)).fetchall()
                open_syms = {str(r["symbol"]).upper().strip() for r in open_rows}
                open_cnt = len(open_syms)
                buy_cands = sorted(
                    [x for x in scan_all if x.get("action") == "buy" and str(x["symbol"]).upper().strip() not in open_syms],
                    key=lambda x: float(x.get("score") or 0),
                    reverse=True,
                )
                use_smart_filter = bool(acc.get("smart_entry_filter", True))
                use_dca = bool(acc.get("dca_enabled", True))
                for cand in buy_cands:
                    if open_cnt >= int(acc["max_positions"]):
                        break
                    if float(acc["cash"]) < 250.0:
                        break
                    sym = str(cand["symbol"]).upper().strip()
                    if sym in open_syms:
                        continue
                    price_usd = live_map.get(sym) or _get_live_coin_price(sym, max_age_sec=3.0)
                    if not price_usd or price_usd <= 0:
                        continue
                    if use_smart_filter:
                        passed, _why = _passes_smart_entry_filter(cand, float(price_usd), acc["owner"])
                        if not passed:
                            filtered_out += 1
                            continue
                    # 2 parçalı alım açıksa ilk girişte bütçenin %60'ını kullan, %40 destek rezervi kalsın
                    entry_try = float(acc["order_size_usd"]) * (0.60 if use_dca else 1.0)
                    cand_tf = str(cand.get("timeframe") or tf)
                    entry_reason = f"ALINIR sinyali ({cand_tf} · 1. Kademe %60)" if use_dca else f"ALINIR sinyali ({cand_tf})"
                    ok = _execute_buy(
                        conn,
                        acc,
                        sym,
                        float(price_usd),
                        entry_try,
                        entry_reason,
                        signal_score=float(cand.get("score") or 0),
                        stop_override_usd=cand.get("stop_price"),
                        target_override_usd=cand.get("target_price"),
                    )
                    if ok:
                        open_syms.add(sym)
                        open_cnt += 1
                        opened.append({"symbol": sym, "price_usd": round(float(price_usd), 6), "score": cand.get("score")})
                        if notify_on:
                            cand_curr = cand.get("currency") or _get_asset_fx_to_try(sym)[1]
                            px_lbl = _fmt_native(float(price_usd), cand_curr)
                            push_custom_alert(
                                title=f"Bot Alım: {sym}",
                                message=f"Skor {float(cand.get('score') or 0):.0f} · {px_lbl} · {entry_try:,.0f} ₺",
                                symbol=sym,
                                price=float(price_usd),
                                kind="bot",
                            )

            auto_ord_stats = {"created": 0, "updated": 0, "canceled": 0}
            if acc.get("auto_orders_enabled", True):
                auto_ord_stats = sync_auto_paper_orders(
                    acc["owner"],
                    conn=conn,
                    acc=acc,
                    scan_all=scan_all,
                    live_map=live_map,
                    today_loss_breached=(today_pnl <= max_daily_loss),
                )

            now = _now_iso()
            if closed:
                note_parts.append(f"{len(closed)} satış")
            if opened:
                note_parts.append(f"{len(opened)} alım")
            if dca_added:
                note_parts.append(f"{len(dca_added)} destek eklemesi")
            if raised_stops:
                note_parts.append(f"{raised_stops} stop yukarı taşındı")
            if auto_ord_stats["created"]:
                note_parts.append(f"{auto_ord_stats['created']} oto emir hazırlandı")
            if auto_ord_stats["updated"]:
                note_parts.append(f"{auto_ord_stats['updated']} oto emir güncellendi")
            if filtered_out and not opened:
                note_parts.append(f"{filtered_out} riskli aday filtrelendi")
            if not note_parts:
                cur_open_cnt = conn.execute(
                    "SELECT COUNT(*) FROM paper_positions WHERE owner = ?",
                    (acc["owner"],),
                ).fetchone()[0]
                scope_lbl = "TÜM" if bot_scope == "all" else "COİN"
                if float(acc["cash"]) < 250.0 and cur_open_cnt > 0:
                    note_parts.append(f"Kontrol edildi ({tf.upper()}·{scope_lbl}) — nakit tükendi, açık pozisyon takip ediliyor")
                elif cur_open_cnt >= int(acc["max_positions"]):
                    note_parts.append(f"Kontrol edildi ({tf.upper()}·{scope_lbl}) — maks. pozisyon dolu, açık pozisyonlar takip ediliyor")
                else:
                    note_parts.append(f"Kontrol edildi ({tf.upper()}·{scope_lbl}) — şu an yeni ALINIR fırsat yok")
            note = " · ".join(note_parts)
            conn.execute(
                "UPDATE paper_accounts SET last_run_at = ?, last_note = ?, updated_at = ? WHERE owner = ?",
                (now, note, now, acc["owner"]),
            )

        return {
            "opened": opened,
            "closed": closed,
            "dca_added": dca_added,
            "filtered_out": filtered_out,
            "auto_orders": auto_ord_stats,
            "note": note,
            "summary": get_paper_summary(owner),
        }


def run_paper_cycles_for_enabled_users() -> int:
    with get_conn() as conn:
        rows = conn.execute("SELECT owner FROM paper_accounts WHERE enabled = 1").fetchall()
    ran = 0
    for r in rows:
        try:
            run_paper_cycle(r["owner"], force=False)
            ran += 1
        except Exception:
            pass
    return ran


def get_paper_chart_markers(owner: str, symbol: str) -> dict:
    """Gerçek mum grafiği üzerine çizilecek açık pozisyon seviyeleri + AL/SAT oklarını döndürür."""
    own = (owner or "admin").strip().lower()
    sym = (symbol or "").upper().strip()
    usd_try = _get_usd_try()
    with get_conn() as conn:
        c_pos, c_trd = run_queries(conn, [
            ("SELECT * FROM paper_positions WHERE owner = ? AND symbol = ?", (own, sym)),
            (
                "SELECT side, price, quantity, gross_usd, realized_pnl, reason, created_at FROM paper_trades WHERE owner = ? AND symbol = ? ORDER BY id ASC",
                (own, sym),
            ),
        ])
        pos = c_pos.fetchone()
        trades = c_trd.fetchall()

    pos_out = None
    if pos:
        live_usd = float(_get_live_coin_price(sym, max_age_sec=3.0) or pos["entry_price"])
        fx_to_try, curr = _get_asset_fx_to_try(sym, usd_try=usd_try)
        mkt_try = float(pos["quantity"]) * (live_usd * fx_to_try)
        unrl_try = mkt_try - float(pos["cost_usd"])
        unrl_pct = (unrl_try / float(pos["cost_usd"]) * 100.0) if float(pos["cost_usd"]) > 0 else 0.0
        pos_out = {
            "symbol": sym,
            "currency": curr,
            "entry_price": float(pos["entry_price"]),
            "stop_price": float(pos["stop_price"]) if pos["stop_price"] else None,
            "target_price": float(pos["target_price"]) if pos["target_price"] else None,
            "peak_price": float(pos["peak_price"]) if pos["peak_price"] else float(pos["entry_price"]),
            "stop_mode": pos["stop_mode"] or "initial",
            "cost_try": round(float(pos["cost_usd"]), 2),
            "unrealized_try": round(unrl_try, 2),
            "unrealized_pct": round(unrl_pct, 2),
            "reason": pos["reason"],
            "opened_at": pos["opened_at"],
            "opened_date": (pos["opened_at"] or "")[:10],
        }

    markers = [
        {
            "side": t["side"],
            "price": float(t["price"]),
            "date": (t["created_at"] or "")[:10],
            "created_at": t["created_at"],
            "gross_try": round(float(t["gross_usd"]), 2),
            "realized_pnl_try": round(float(t["realized_pnl"]), 2) if t["realized_pnl"] is not None else None,
            "reason": t["reason"],
        }
        for t in trades
    ]
    return {"symbol": sym, "position": pos_out, "trades": markers}


def get_paper_summary(owner: str, _skip_order_check: bool = False) -> dict:
    own = (owner or "admin").strip().lower()
    usd_try = _get_usd_try()
    with get_conn() as conn:
        c_acc, c_pos, c_trd, c_stats, c_fees, c_ord, c_curve = run_queries(conn, [
            ("SELECT * FROM paper_accounts WHERE owner = ?", (own,)),
            ("SELECT * FROM paper_positions WHERE owner = ? ORDER BY opened_at DESC", (own,)),
            ("SELECT * FROM paper_trades WHERE owner = ? ORDER BY id DESC LIMIT 40", (own,)),
            (
                """
                SELECT
                    COUNT(*) AS closed_count,
                    SUM(CASE WHEN realized_pnl > 0 THEN 1 ELSE 0 END) AS win_count,
                    COALESCE(SUM(realized_pnl), 0) AS realized_total
                FROM paper_trades
                WHERE owner = ? AND side = 'SELL'
                """,
                (own,),
            ),
            ("SELECT COALESCE(SUM(fee_usd), 0) AS f FROM paper_trades WHERE owner = ?", (own,)),
            ("SELECT * FROM paper_orders WHERE owner = ? AND status = 'OPEN' ORDER BY id DESC", (own,)),
            ("SELECT id, symbol, side, realized_pnl, fee_usd, created_at FROM paper_trades WHERE owner = ? ORDER BY id ASC LIMIT 500", (own,)),
        ])
        acc_row = c_acc.fetchone()
        pos_rows = c_pos.fetchall()
        trade_rows = c_trd.fetchall()
        stats_row = c_stats.fetchone()
        all_fees_row = c_fees.fetchone()
        order_rows = c_ord.fetchall()
        curve_rows = c_curve.fetchall()

    if not acc_row:
        acc = ensure_paper_account(own)
    else:
        acc = dict(acc_row)
        acc["enabled"] = bool(acc["enabled"])
        acc["auto_orders_enabled"] = bool(acc.get("auto_orders_enabled", 1))
        acc["smart_entry_filter"] = bool(acc.get("smart_entry_filter", 1))
        acc["time_stop_min"] = int(acc.get("time_stop_min", 60) or 0)
        acc["dca_enabled"] = bool(acc.get("dca_enabled", 1))
        acc["notify_opportunities"] = bool(acc.get("notify_opportunities", 1))
        acc["currency"] = "TRY"
        acc["order_size_try"] = float(acc["order_size_usd"])

    need_syms = [str(r["symbol"]).upper().strip() for r in pos_rows] + [
        str(r["symbol"]).upper().strip() for r in order_rows
    ] + [str(t["symbol"]).upper().strip() for t in trade_rows]
    meta_map = _get_assets_meta_map(need_syms)
    live_prices, live_updated_at, price_source = _get_live_coin_prices(need_syms, max_age_sec=6.0)

    # Açık bekleyen emirlerden hedef fiyatı aşan VEYA açık pozisyonda Kâr Kilidi yukarı taşınacak olan varsa anında işle
    if not _skip_order_check and (order_rows or pos_rows):
        needs_check = False
        for o in order_rows:
            sym_u = str(o["symbol"]).upper().strip()
            lp = live_prices.get(sym_u)
            if not lp or lp <= 0:
                continue
            tp = float(o["target_price"])
            sd = str(o["side"]).upper()
            ot = str(o["order_type"]).upper()
            if (sd == "BUY" and ot == "LIMIT" and lp <= tp) or \
               (sd == "BUY" and ot == "STOP" and lp >= tp) or \
               (sd == "SELL" and ot == "LIMIT" and lp >= tp) or \
               (sd == "SELL" and ot == "STOP" and lp <= tp):
                needs_check = True
                break
        if not needs_check and pos_rows:
            for r in pos_rows:
                sym_u = str(r["symbol"]).upper().strip()
                lp = live_prices.get(sym_u)
                if not lp or lp <= 0:
                    continue
                old_stop = float(r["stop_price"]) if r["stop_price"] else 0.0
                new_stop, _, _, _ = _compute_profit_lock_stop(r, acc, float(lp))
                if new_stop > old_stop + 1e-12 or (old_stop > 0 and float(lp) <= old_stop):
                    needs_check = True
                    break
        if needs_check:
            check_paper_orders(own)
            return get_paper_summary(own, _skip_order_check=True)

    positions = []
    pos_value_try = 0.0
    unrealized_try = 0.0
    for r in pos_rows:
        p = dict(r)
        sym_u = str(p["symbol"]).upper().strip()
        fx_to_try, curr = _get_asset_fx_to_try(sym_u, meta_map=meta_map, usd_try=usd_try)
        live_native = float(live_prices.get(sym_u) or p["entry_price"])
        mkt_val_try = float(p["quantity"]) * (live_native * fx_to_try)
        cost_try = float(p["cost_usd"])
        unrl_try = mkt_val_try - cost_try
        unrl_pct = (unrl_try / cost_try * 100.0) if cost_try > 0 else 0.0
        pos_value_try += mkt_val_try
        unrealized_try += unrl_try
        p["currency"] = curr
        p["category"] = str((meta_map.get(sym_u) or {}).get("primary_category") or "coin").lower()
        p["live_price"] = live_native
        p["cost_try"] = round(cost_try, 2)
        p["market_value"] = round(mkt_val_try, 2)
        p["unrealized_pnl"] = round(unrl_try, 2)
        p["unrealized_pct"] = round(unrl_pct, 2)
        positions.append(p)

    orders = []
    for o in order_rows:
        od = dict(o)
        sym_u = str(od["symbol"]).upper().strip()
        _fx, curr = _get_asset_fx_to_try(sym_u, meta_map=meta_map, usd_try=usd_try)
        live_native = float(live_prices.get(sym_u) or 0.0)
        tprice = float(od["target_price"])
        dist_pct = ((tprice - live_native) / live_native * 100.0) if live_native > 0 else None
        raw_note = str(od.get("note") or "")
        is_auto = raw_note.startswith("[OTO:")
        clean_note = raw_note.split("]", 1)[1].strip() if (is_auto and "]" in raw_note) else raw_note
        od["currency"] = curr
        od["category"] = str((meta_map.get(sym_u) or {}).get("primary_category") or "coin").lower()
        od["is_auto"] = is_auto
        od["note_clean"] = clean_note
        od["live_price"] = live_native if live_native > 0 else None
        od["distance_pct"] = round(dist_pct, 2) if dist_pct is not None else None
        orders.append(od)

    trades_out = []
    for t in trade_rows:
        td = dict(t)
        sym_u = str(td["symbol"]).upper().strip()
        _fx, curr = _get_asset_fx_to_try(sym_u, meta_map=meta_map, usd_try=usd_try)
        td["currency"] = curr
        trades_out.append(td)

    cash_try = float(acc["cash"])
    initial_try = float(acc["initial_cash"])
    total_equity_try = cash_try + pos_value_try
    net_pnl_try = total_equity_try - initial_try
    net_pnl_pct = (net_pnl_try / initial_try * 100.0) if initial_try > 0 else 0.0
    closed_cnt = int(stats_row["closed_count"] or 0)
    win_cnt = int(stats_row["win_count"] or 0)

    # Bakiye eğrisi (equity curve) ve performans karnesi
    running_eq = initial_try
    curve_pts = []
    if curve_rows:
        curve_pts.append({"label": "Başlangıç", "at": curve_rows[0]["created_at"], "equity": round(initial_try, 2), "side": "START"})
    else:
        curve_pts.append({"label": "Başlangıç", "at": acc.get("updated_at") or _now_iso(), "equity": round(initial_try, 2), "side": "START"})

    total_buys = 0
    total_sells = 0
    sum_wins = 0.0
    sum_losses = 0.0
    best_trade = None
    worst_trade = None
    closed_pnls = []
    for tr in curve_rows:
        side = str(tr["side"] or "").upper()
        sym_tr = str(tr["symbol"] or "")
        at_tr = tr["created_at"]
        if side == "BUY":
            total_buys += 1
            running_eq -= float(tr["fee_usd"] or 0.0)
            curve_pts.append({"label": f"{sym_tr} AL", "at": at_tr, "equity": round(running_eq, 2), "side": "BUY"})
        elif side == "SELL":
            total_sells += 1
            pnl = float(tr["realized_pnl"] or 0.0)
            running_eq += pnl
            closed_pnls.append(pnl)
            if pnl > 0:
                sum_wins += pnl
            elif pnl < 0:
                sum_losses += abs(pnl)
            if best_trade is None or pnl > best_trade["pnl"]:
                best_trade = {"symbol": sym_tr, "pnl": round(pnl, 2), "at": at_tr}
            if worst_trade is None or pnl < worst_trade["pnl"]:
                worst_trade = {"symbol": sym_tr, "pnl": round(pnl, 2), "at": at_tr}
            curve_pts.append({"label": f"{sym_tr} SAT", "at": at_tr, "equity": round(running_eq, 2), "side": "SELL"})

    curve_pts.append({"label": "Şimdi", "at": live_updated_at or _now_iso(), "equity": round(total_equity_try, 2), "side": "NOW"})
    if len(curve_pts) > 60:
        curve_pts = [curve_pts[0]] + curve_pts[-59:]

    peak_eq = initial_try
    max_dd_pct = 0.0
    for pt in curve_pts:
        eq = float(pt["equity"])
        if eq > peak_eq:
            peak_eq = eq
        if peak_eq > 0:
            dd = (eq - peak_eq) / peak_eq * 100.0
            if dd < max_dd_pct:
                max_dd_pct = dd

    avg_pnl = (sum(closed_pnls) / len(closed_pnls)) if closed_pnls else 0.0
    profit_factor = round(sum_wins / sum_losses, 2) if sum_losses > 0 else (None if sum_wins == 0 else 99.9)

    return {
        "currency": "TRY",
        "usd_try": round(usd_try, 4),
        "live_updated_at": live_updated_at,
        "price_source": price_source or "Binance",
        "config": acc,
        "kpis": {
            "total_equity": round(total_equity_try, 2),
            "cash": round(cash_try, 2),
            "positions_value": round(pos_value_try, 2),
            "initial_cash": round(initial_try, 2),
            "net_pnl": round(net_pnl_try, 2),
            "net_pnl_pct": round(net_pnl_pct, 2),
            "unrealized_pnl": round(unrealized_try, 2),
            "realized_pnl": round(float(stats_row["realized_total"] or 0.0), 2),
            "total_fees": round(float(all_fees_row["f"] or 0.0), 2),
            "closed_trades": closed_cnt,
            "win_trades": win_cnt,
            "win_rate_pct": round((win_cnt / closed_cnt * 100.0), 1) if closed_cnt > 0 else 0.0,
        },
        "performance": {
            "equity_curve": curve_pts,
            "peak_equity": round(peak_eq, 2),
            "max_drawdown_pct": round(max_dd_pct, 2),
            "avg_trade_pnl": round(avg_pnl, 2),
            "profit_factor": profit_factor,
            "best_trade": best_trade,
            "worst_trade": worst_trade,
            "total_buys": total_buys,
            "total_sells": total_sells,
        },
        "positions": positions,
        "orders": orders,
        "trades": trades_out,
    }


def get_paper_leaderboard(current_user: str = "") -> dict:
    """Tüm kullanıcıların sanal 100.000 ₺ deneme hesaplarının gizlilik dostu % getiri sıralaması."""
    usd_try = _get_usd_try()
    with get_conn() as conn:
        c_acc, c_pos, c_stats = run_queries(conn, [
            ("SELECT owner, initial_cash, cash, timeframe FROM paper_accounts", ()),
            ("SELECT owner, symbol, quantity, entry_price FROM paper_positions", ()),
            (
                """
                SELECT owner,
                       COUNT(*) AS closed_count,
                       SUM(CASE WHEN realized_pnl > 0 THEN 1 ELSE 0 END) AS win_count
                FROM paper_trades
                WHERE side = 'SELL'
                GROUP BY owner
                """,
                (),
            ),
        ])
        acc_rows = c_acc.fetchall()
        pos_rows = c_pos.fetchall()
        stat_rows = c_stats.fetchall()

    all_syms = sorted({str(p["symbol"]).upper().strip() for p in pos_rows if p["symbol"]})
    lb_meta = _get_assets_meta_map(all_syms) if all_syms else {}
    live_prices, live_upd, _src = _get_live_coin_prices(all_syms, max_age_sec=10.0) if all_syms else ({}, None, None)

    pos_val_by_owner: dict[str, float] = {}
    pos_cnt_by_owner: dict[str, int] = {}
    for p in pos_rows:
        own = str(p["owner"] or "").strip().lower()
        sym = str(p["symbol"] or "").upper().strip()
        px = float(live_prices.get(sym) or p["entry_price"] or 0.0)
        fx_to_try, _curr = _get_asset_fx_to_try(sym, meta_map=lb_meta, usd_try=usd_try)
        pos_val_by_owner[own] = pos_val_by_owner.get(own, 0.0) + (float(p["quantity"] or 0.0) * px * fx_to_try)
        pos_cnt_by_owner[own] = pos_cnt_by_owner.get(own, 0) + 1

    stat_by_owner = {str(s["owner"] or "").strip().lower(): s for s in stat_rows}

    items = []
    cur_me = (current_user or "").strip().lower()
    for a in acc_rows:
        own = str(a["owner"] or "").strip().lower()
        init_c = float(a["initial_cash"] or 100000.0)
        cash_c = float(a["cash"] or 0.0)
        pos_v = pos_val_by_owner.get(own, 0.0)
        eq = cash_c + pos_v
        pct = ((eq - init_c) / init_c * 100.0) if init_c > 0 else 0.0
        st = stat_by_owner.get(own)
        closed_cnt = int(st["closed_count"] or 0) if st else 0
        win_cnt = int(st["win_count"] or 0) if st else 0
        items.append({
            "username": own,
            "is_me": (own == cur_me),
            "net_pnl_pct": round(pct, 2),
            "win_rate_pct": round((win_cnt / closed_cnt * 100.0), 1) if closed_cnt > 0 else 0.0,
            "closed_trades": closed_cnt,
            "open_positions": pos_cnt_by_owner.get(own, 0),
        })

    items.sort(key=lambda x: (x["net_pnl_pct"], x["win_rate_pct"], x["closed_trades"]), reverse=True)
    for idx, it in enumerate(items, start=1):
        it["rank"] = idx

    return {"items": items, "updated_at": live_upd or _now_iso()}
