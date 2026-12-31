# -*- coding: utf-8 -*-
"""
Sanal Otomatik İşlem Botu (Paper Trading — ₺100.000 TL, %100 Risksiz).
Gerçek para veya borsa API anahtarı KULLANMAZ.
Canlı Binance fiyatları (USD/TRY ile anlık TL karşılığı) ve coin_signals (1h / 1d)
indikatör + destek/direnç seviyeleriyle gerçek grafikte AL/SAT işaretçili sanal işlem yapar.
"""
import threading
from datetime import datetime, timezone

from db import get_conn, get_latest_coin_scan, get_latest_price_value, get_latest_prices_map, run_queries
from fetcher import _get_cached_usd_try, get_live_crypto_price, get_live_crypto_prices

_PAPER_LOCK = threading.RLock()

DEFAULT_CONFIG = {
    "enabled": False,
    "timeframe": "1h",
    "initial_cash": 100000.0,
    "cash": 100000.0,
    "order_size_usd": 15000.0,  # TL cinsinden işlem tutarı (geriye dönük sütun adı korunur)
    "max_positions": 5,
    "stop_loss_pct": 4.0,
    "take_profit_pct": 8.0,
    "commission_pct": 0.1,
    "daily_loss_limit_pct": 8.0,
    "breakeven_trigger_pct": 3.0,
    "trailing_stop_pct": 3.0,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _get_usd_try() -> float:
    val = _get_cached_usd_try(max_age_sec=60.0)
    if not val or float(val) <= 0:
        val = get_latest_price_value("USD/TRY")
    return float(val) if val and float(val) > 0 else 50.0


def _get_live_coin_price(symbol: str, max_age_sec: float = 3.0) -> float | None:
    sym = (symbol or "").upper().strip()
    if not sym:
        return None
    live = get_live_crypto_price(sym, max_age_sec=max_age_sec)
    if live and live > 0:
        return float(live)
    db_val = get_latest_price_value(sym)
    return float(db_val) if db_val and float(db_val) > 0 else None


def _get_live_coin_prices(symbols: list[str], max_age_sec: float = 3.0) -> tuple[dict[str, float], str | None, str | None]:
    clean = sorted({(s or "").upper().strip() for s in symbols if s and s.strip()})
    if not clean:
        return {}, None, None
    prices, updated_at, source = get_live_crypto_prices(clean, max_age_sec=max_age_sec)
    missing = [s for s in clean if s not in prices or not prices[s]]
    if missing:
        db_map = get_latest_prices_map(missing)
        for s, val in db_map.items():
            if val and val > 0:
                prices[s] = float(val)
    return prices, updated_at, source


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
    d["currency"] = "TRY"
    d["order_size_try"] = float(d["order_size_usd"])
    return d


def update_paper_config(owner: str, updates: dict) -> dict:
    with _PAPER_LOCK:
        acc = ensure_paper_account(owner)
        enabled = bool(updates.get("enabled", acc["enabled"]))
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
                SET enabled = ?, timeframe = ?, order_size_usd = ?, max_positions = ?,
                    stop_loss_pct = ?, take_profit_pct = ?, commission_pct = ?,
                    daily_loss_limit_pct = ?, breakeven_trigger_pct = ?, trailing_stop_pct = ?,
                    updated_at = ?
                WHERE owner = ?
                """,
                (1 if enabled else 0, tf, order_size, max_pos, sl, tp, comm, dll, be_pct, tr_pct, now, acc["owner"]),
            )
        return ensure_paper_account(owner)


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
    """İndikatör destek/direnç seviyelerini güvenli aralıkta kullanır, yoksa % stop/hedefe döner."""
    default_stop = price_usd * (1.0 - sl_pct / 100.0)
    default_target = price_usd * (1.0 + tp_pct / 100.0)

    stop_p = default_stop
    if stop_sig and 0 < float(stop_sig) < price_usd:
        dist = (price_usd - float(stop_sig)) / price_usd * 100.0
        if 0.8 <= dist <= 18.0:
            stop_p = float(stop_sig)

    target_p = default_target
    if target_sig and float(target_sig) > price_usd:
        dist = (float(target_sig) - price_usd) / price_usd * 100.0
        if 1.0 <= dist <= 35.0:
            target_p = float(target_sig)

    return stop_p, target_p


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

    usd_try = _get_usd_try()
    comm_rate = float(acc["commission_pct"]) / 100.0
    fee_try = spend_try * comm_rate
    net_try = spend_try - fee_try
    price_try = price_usd * usd_try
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
    return True


def _execute_sell(conn, acc: dict, pos_row, price_usd: float, reason: str, sell_pct: float = 100.0) -> float | None:
    total_qty = float(pos_row["quantity"])
    total_cost = float(pos_row["cost_usd"])
    pct = max(1.0, min(100.0, float(sell_pct or 100.0)))
    is_full = pct >= 99.9
    ratio = 1.0 if is_full else (pct / 100.0)
    qty = total_qty * ratio
    cost_try = total_cost * ratio

    usd_try = _get_usd_try()
    comm_rate = float(acc["commission_pct"]) / 100.0
    gross_try = qty * (price_usd * usd_try)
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
    sym = (symbol or "").upper().strip()
    if not sym:
        return False, "Bir coin sembolü gir (örn: BTC, ETH)."
    if amount_try < 250:
        return False, "Minimum alım tutarı 250 ₺ olmalıdır."
    price_usd = _get_live_coin_price(sym, max_age_sec=3.0)
    if not price_usd or price_usd <= 0:
        return False, f"'{sym}' için canlı fiyat bulunamadı."
    if stop_price is not None and (stop_price <= 0 or stop_price >= price_usd):
        return False, f"Stop-Loss fiyatı güncel fiyatın (${price_usd:,.4f}) altında olmalıdır."
    if target_price is not None and target_price <= price_usd:
        return False, f"Hedef (Take-Profit) fiyatı güncel fiyatın (${price_usd:,.4f}) üstünde olmalıdır."

    with _PAPER_LOCK:
        acc = ensure_paper_account(owner)
        has_custom = (stop_price is not None) or (target_price is not None)
        sig = None
        if not has_custom:
            scan_all = get_latest_coin_scan(action_filter="all", timeframe=acc["timeframe"]).get("items", [])
            sig = next((x for x in scan_all if x["symbol"] == sym), None)
        stop_ov = stop_price if stop_price is not None else (sig.get("stop_price") if sig else None)
        target_ov = target_price if target_price is not None else (sig.get("target_price") if sig else None)
        with get_conn() as conn:
            existing = conn.execute(
                "SELECT id FROM paper_positions WHERE owner = ? AND symbol = ?",
                (acc["owner"], sym),
            ).fetchone()
            if not existing:
                cnt = conn.execute("SELECT COUNT(*) FROM paper_positions WHERE owner = ?", (acc["owner"],)).fetchone()[0]
                if cnt >= int(acc["max_positions"]):
                    return False, f"Maksimum açık pozisyon limitine ({acc['max_positions']}) ulaşıldı."
            ok = _execute_buy(
                conn, acc, sym, float(price_usd), float(amount_try),
                ("Manuel Ek Alım" if existing else "Manuel Piyasa Alımı") + (f" ({acc['timeframe']} seviye)" if sig else ""),
                signal_score=float(sig["score"]) if (sig and sig.get("score") is not None) else None,
                stop_override_usd=stop_ov,
                target_override_usd=target_ov,
                allow_add=True,
                strict_custom_levels=has_custom,
            )
            if not ok:
                return False, "Yetersiz sanal nakit (en az 250 ₺ gerekli)."
    verb = "pozisyonuna ekleme yapıldı" if existing else "sanal olarak alındı"
    return True, f"{sym} {verb} ({amount_try:,.2f} ₺ · ${price_usd:,.4f})."


def manual_paper_sell(owner: str, symbol: str, sell_pct: float = 100.0) -> tuple[bool, str]:
    sym = (symbol or "").upper().strip()
    if not sym:
        return False, "Bir coin sembolü gir (örn: BTC, ETH)."
    pct = max(5.0, min(100.0, float(sell_pct or 100.0)))
    price_usd = _get_live_coin_price(sym, max_age_sec=3.0)
    if not price_usd or price_usd <= 0:
        return False, f"'{sym}' için canlı fiyat bulunamadı."
    with _PAPER_LOCK:
        acc = ensure_paper_account(owner)
        with get_conn() as conn:
            pos = conn.execute(
                "SELECT * FROM paper_positions WHERE owner = ? AND symbol = ?",
                (acc["owner"], sym),
            ).fetchone()
            if not pos:
                return False, f"'{sym}' için açık sanal pozisyon bulunamadı."
            pnl_try = _execute_sell(conn, acc, pos, float(price_usd), "Manuel Piyasa Satışı", sell_pct=pct)
            if pnl_try is None:
                return False, f"'{sym}' pozisyonu zaten kapatılmış."
    if pct >= 99.9:
        return True, f"{sym} tamamen satıldı (K/Z: {pnl_try:+,.2f} ₺ · ${price_usd:,.4f})."
    return True, f"{sym} pozisyonunun %{pct:.0f}'i satıldı (K/Z: {pnl_try:+,.2f} ₺ · ${price_usd:,.4f})."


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
    sym = (symbol or "").upper().strip()
    sd = (side or "BUY").upper().strip()
    otype = (order_type or "MARKET").upper().strip()
    if sd not in ("BUY", "SELL"):
        return False, "Emir yönü AL (BUY) veya SAT (SELL) olmalıdır."
    if otype not in ("MARKET", "LIMIT", "STOP"):
        return False, "Emir tipi MARKET, LIMIT veya STOP olmalıdır."
    if not sym:
        return False, "Lütfen bir coin sembolü seç (örn: BTC, ETH, SOL)."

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
        return False, "Bekleyen emir için geçerli bir hedef fiyat ($) girmelisin."

    live_usd = _get_live_coin_price(sym, max_age_sec=3.0)
    if not live_usd or live_usd <= 0:
        return False, f"'{sym}' için canlı fiyat bulunamadı."

    # Yön doğrulaması (yanlışlıkla anında dolacak ters fiyat engeli)
    if sd == "BUY" and otype == "LIMIT" and tprice >= live_usd:
        return False, f"Limit Alım fiyatı güncel fiyatın (${live_usd:,.4f}) altında olmalıdır. Hemen almak için 'Piyasa', kırılımda almak için 'Stop' seç."
    if sd == "BUY" and otype == "STOP" and tprice <= live_usd:
        return False, f"Stop (Kırılım) Alım fiyatı güncel fiyatın (${live_usd:,.4f}) üstünde olmalıdır."
    if sd == "SELL" and otype == "LIMIT" and tprice <= live_usd:
        return False, f"Limit Satış fiyatı güncel fiyatın (${live_usd:,.4f}) üstünde olmalıdır. Hemen satmak için 'Piyasa', zarar kesmek için 'Stop' seç."
    if sd == "SELL" and otype == "STOP" and tprice >= live_usd:
        return False, f"Stop Satış fiyatı güncel fiyatın (${live_usd:,.4f}) altında olmalıdır."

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
    return True, f"{sym} için {lbl} emri kaydedildi (Hedef: ${tprice:,.4f} · {detail}). Fiyat ulaşınca otomatik işlenecek."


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
    Açık (OPEN) limit/stop emirlerini canlı Binance fiyatlarıyla kontrol eder ve
    tetiklenenleri otomatik olarak gerçekleştirir (otomatik bot kapalı olsa bile çalışır!).
    """
    global _HAS_OPEN_ORDERS_HINT
    if owner is None and not _HAS_OPEN_ORDERS_HINT:
        return []
    executed: list[dict] = []
    with _PAPER_LOCK:
        with get_conn() as conn:
            if owner is not None:
                own = (owner or "admin").strip().lower()
                rows = conn.execute(
                    "SELECT * FROM paper_orders WHERE owner = ? AND status = 'OPEN' ORDER BY id ASC",
                    (own,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM paper_orders WHERE status = 'OPEN' ORDER BY id ASC"
                ).fetchall()
                if not rows:
                    _HAS_OPEN_ORDERS_HINT = False
                    return []

            if not rows:
                return []

            syms = [str(r["symbol"]).upper().strip() for r in rows]
            live_map, _, _ = _get_live_coin_prices(syms, max_age_sec=3.0)
            acc_cache: dict[str, dict] = {}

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
                acc = acc_cache.get(own_u)
                if acc is None:
                    acc = ensure_paper_account(own_u)
                    acc_cache[own_u] = acc

                now = _now_iso()
                # Atomik sahiplenme: çift tetiklenmeyi kesin olarak önler
                claim = conn.execute(
                    "UPDATE paper_orders SET status = 'FILLED', filled_price = ?, filled_at = ? WHERE id = ? AND owner = ? AND status = 'OPEN'",
                    (live_usd, now, order["id"], own_u),
                )
                if claim.rowcount == 0:
                    continue

                if sd == "BUY":
                    lbl = "Limit Alım Emri" if otype == "LIMIT" else "Stop Alım Emri"
                    sp = _parse_opt_float(order["stop_price"])
                    tp = _parse_opt_float(order["target_tp_price"])
                    ok = _execute_buy(
                        conn,
                        acc,
                        sym,
                        live_usd,
                        float(order["amount_try"] or acc["order_size_usd"]),
                        f"{lbl} (${target:,.4f})",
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
                    lbl = "Limit Satış Emri" if otype == "LIMIT" else "Stop Satış Emri"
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
                    pnl = _execute_sell(conn, acc, pos, live_usd, f"{lbl} (${target:,.4f})", sell_pct=float(order["sell_pct"] or 100.0))
                    if pnl is not None:
                        executed.append({"id": order["id"], "owner": own_u, "symbol": sym, "side": "SELL", "price": live_usd, "pnl_try": round(pnl, 2)})
                    else:
                        conn.execute(
                            "UPDATE paper_orders SET status = 'FAILED', note = ? WHERE id = ?",
                            ("Tetiklendi ancak pozisyon kapatılamadı.", order["id"]),
                        )

            if owner is None:
                rem = conn.execute("SELECT COUNT(*) FROM paper_orders WHERE status = 'OPEN'").fetchone()[0]
                _HAS_OPEN_ORDERS_HINT = rem > 0
    return executed


def check_paper_orders_for_all_users() -> int:
    try:
        return len(check_paper_orders(owner=None))
    except Exception:
        return 0


def run_paper_cycle(owner: str, force: bool = False) -> dict:
    """
    Tek bir otomatik sanal işlem turu çalıştırır:
      1. Stop-Loss, Take-Profit ve SATILIR sinyali olan pozisyonları kapatır.
      2. Kill-switch aşılmadıysa en yüksek skorlu ALINIR coinlerini gerçek destek/direnç stop/hedefiyle açar.
    """
    with _PAPER_LOCK:
        acc = ensure_paper_account(owner)
        if not force and not acc["enabled"]:
            return {"skipped": True, "reason": "Bot kapalı"}

        tf = acc["timeframe"]
        scan_all = get_latest_coin_scan(action_filter="all", timeframe=tf).get("items", [])
        sig_map = {x["symbol"]: x for x in scan_all}
        today_prefix = _now_iso()[:10]
        opened = []
        closed = []
        note_parts = []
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
            be_pct = float(acc.get("breakeven_trigger_pct") or 0.0)
            tr_pct = float(acc.get("trailing_stop_pct") or 0.0)
            comm_rate = float(acc.get("commission_pct") or 0.1) / 100.0
            raised_stops = 0

            for pos in positions:
                sym = pos["symbol"]
                price_usd = live_map.get(sym.upper()) or _get_live_coin_price(sym, max_age_sec=3.0)
                if not price_usd or price_usd <= 0:
                    continue
                price_usd = float(price_usd)
                entry_usd = float(pos["entry_price"])
                cur_stop = float(pos["stop_price"]) if pos["stop_price"] else 0.0
                peak_usd = max(float(pos["peak_price"] or entry_usd), price_usd)
                stop_mode = pos["stop_mode"] or "initial"

                # Başabaş (Break-Even) ve İz Süren (Trailing) Stop sadece YUKARI hareket eder!
                gain_pct = ((peak_usd - entry_usd) / entry_usd * 100.0) if entry_usd > 0 else 0.0
                new_stop = cur_stop
                new_mode = stop_mode

                if be_pct > 0 and gain_pct >= be_pct:
                    # Alış + satış komisyonu + %0.05 tampon = gerçek başabaş
                    be_price = entry_usd * (1.0 + 2.0 * comm_rate + 0.0005)
                    if be_price > new_stop:
                        new_stop = be_price
                        new_mode = "breakeven"

                if tr_pct > 0 and gain_pct >= max(tr_pct, be_pct * 0.5):
                    tr_price = peak_usd * (1.0 - tr_pct / 100.0)
                    if tr_price > new_stop:
                        new_stop = tr_price
                        new_mode = "trailing"

                if new_stop > cur_stop + 1e-12 or peak_usd > float(pos["peak_price"] or 0.0) + 1e-12:
                    conn.execute(
                        "UPDATE paper_positions SET stop_price = ?, peak_price = ?, stop_mode = ? WHERE id = ?",
                        (new_stop, peak_usd, new_mode, pos["id"]),
                    )
                    if new_stop > cur_stop + 1e-12:
                        raised_stops += 1

                sig = sig_map.get(sym)
                sell_reason = None
                if new_stop > 0 and price_usd <= new_stop:
                    if new_mode == "trailing":
                        sell_reason = "İz Süren Stop (Trailing)"
                    elif new_mode == "breakeven":
                        sell_reason = "Başabaş Stop (Break-Even)"
                    else:
                        sell_reason = "Stop-Loss"
                elif pos["target_price"] and price_usd >= float(pos["target_price"]):
                    sell_reason = "Take-Profit"
                elif sig and sig.get("action") == "sell":
                    sell_reason = f"SATILIR sinyali ({tf})"
                if sell_reason:
                    pnl_try = _execute_sell(conn, acc, pos, price_usd, sell_reason)
                    if pnl_try is not None:
                        closed.append({"symbol": sym, "reason": sell_reason, "pnl_try": round(pnl_try, 2)})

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
                    ok = _execute_buy(
                        conn,
                        acc,
                        sym,
                        float(price_usd),
                        float(acc["order_size_usd"]),
                        f"ALINIR sinyali ({tf})",
                        signal_score=float(cand.get("score") or 0),
                        stop_override_usd=cand.get("stop_price"),
                        target_override_usd=cand.get("target_price"),
                    )
                    if ok:
                        open_syms.add(sym)
                        open_cnt += 1
                        opened.append({"symbol": sym, "price_usd": round(float(price_usd), 6), "score": cand.get("score")})

            now = _now_iso()
            if closed:
                note_parts.append(f"{len(closed)} satış")
            if opened:
                note_parts.append(f"{len(opened)} alım")
            if raised_stops:
                note_parts.append(f"{raised_stops} stop yukarı taşındı")
            if not note_parts:
                note_parts.append(f"Kontrol edildi ({tf.upper()}) — şu an yeni ALINIR coin yok")
            note = " · ".join(note_parts)
            conn.execute(
                "UPDATE paper_accounts SET last_run_at = ?, last_note = ?, updated_at = ? WHERE owner = ?",
                (now, note, now, acc["owner"]),
            )

        return {"opened": opened, "closed": closed, "note": note, "summary": get_paper_summary(owner)}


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
        mkt_try = float(pos["quantity"]) * (live_usd * usd_try)
        unrl_try = mkt_try - float(pos["cost_usd"])
        unrl_pct = (unrl_try / float(pos["cost_usd"]) * 100.0) if float(pos["cost_usd"]) > 0 else 0.0
        pos_out = {
            "symbol": sym,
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
        c_acc, c_pos, c_trd, c_stats, c_fees, c_ord = run_queries(conn, [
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
        ])
        acc_row = c_acc.fetchone()
        pos_rows = c_pos.fetchall()
        trade_rows = c_trd.fetchall()
        stats_row = c_stats.fetchone()
        all_fees_row = c_fees.fetchone()
        order_rows = c_ord.fetchall()

    if not acc_row:
        acc = ensure_paper_account(own)
    else:
        acc = dict(acc_row)
        acc["enabled"] = bool(acc["enabled"])
        acc["currency"] = "TRY"
        acc["order_size_try"] = float(acc["order_size_usd"])

    need_syms = [str(r["symbol"]).upper().strip() for r in pos_rows] + [
        str(r["symbol"]).upper().strip() for r in order_rows
    ]
    live_prices, live_updated_at, price_source = _get_live_coin_prices(need_syms, max_age_sec=3.0)

    # Açık bekleyen emirlerden hedef fiyatı canlı fiyatta aşan varsa anında gerçekleştir
    if not _skip_order_check and order_rows:
        any_crossed = False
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
                any_crossed = True
                break
        if any_crossed:
            if check_paper_orders(own):
                return get_paper_summary(own, _skip_order_check=True)

    positions = []
    pos_value_try = 0.0
    unrealized_try = 0.0
    for r in pos_rows:
        p = dict(r)
        sym_u = str(p["symbol"]).upper().strip()
        live_usd = float(live_prices.get(sym_u) or p["entry_price"])
        mkt_val_try = float(p["quantity"]) * (live_usd * usd_try)
        cost_try = float(p["cost_usd"])
        unrl_try = mkt_val_try - cost_try
        unrl_pct = (unrl_try / cost_try * 100.0) if cost_try > 0 else 0.0
        pos_value_try += mkt_val_try
        unrealized_try += unrl_try
        p["live_price"] = live_usd
        p["cost_try"] = round(cost_try, 2)
        p["market_value"] = round(mkt_val_try, 2)
        p["unrealized_pnl"] = round(unrl_try, 2)
        p["unrealized_pct"] = round(unrl_pct, 2)
        positions.append(p)

    orders = []
    for o in order_rows:
        od = dict(o)
        sym_u = str(od["symbol"]).upper().strip()
        live_usd = float(live_prices.get(sym_u) or 0.0)
        tprice = float(od["target_price"])
        dist_pct = ((tprice - live_usd) / live_usd * 100.0) if live_usd > 0 else None
        od["live_price"] = live_usd if live_usd > 0 else None
        od["distance_pct"] = round(dist_pct, 2) if dist_pct is not None else None
        orders.append(od)

    cash_try = float(acc["cash"])
    initial_try = float(acc["initial_cash"])
    total_equity_try = cash_try + pos_value_try
    net_pnl_try = total_equity_try - initial_try
    net_pnl_pct = (net_pnl_try / initial_try * 100.0) if initial_try > 0 else 0.0
    closed_cnt = int(stats_row["closed_count"] or 0)
    win_cnt = int(stats_row["win_count"] or 0)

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
        "positions": positions,
        "orders": orders,
        "trades": [dict(t) for t in trade_rows],
    }
