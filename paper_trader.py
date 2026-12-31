# -*- coding: utf-8 -*-
"""
Sanal Otomatik İşlem Botu (Paper Trading — %100 Risksiz Simülasyon).
Gerçek para veya borsa API anahtarı KULLANMAZ.
Canlı Binance fiyatları ve coin_signals (1h / 1d) indikatör sinyalleriyle
komisyon, stop-loss, take-profit ve günlük zarar limiti (kill-switch) dahil
sanal alım-satım yürütür.
"""
from datetime import datetime, timezone

from db import get_conn, get_latest_coin_scan, get_latest_price_value

DEFAULT_CONFIG = {
    "enabled": False,
    "timeframe": "1d",
    "initial_cash": 10000.0,
    "cash": 10000.0,
    "order_size_usd": 1000.0,
    "max_positions": 5,
    "stop_loss_pct": 5.0,
    "take_profit_pct": 10.0,
    "commission_pct": 0.1,
    "daily_loss_limit_pct": 8.0,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def ensure_paper_account(owner: str) -> dict:
    own = (owner or "admin").strip().lower()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM paper_accounts WHERE owner = ?", (own,)).fetchone()
        if not row:
            now = _now_iso()
            conn.execute(
                """
                INSERT INTO paper_accounts (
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
                    None, "Hazır — sanal bakiye $10.000", now,
                ),
            )
            row = conn.execute("SELECT * FROM paper_accounts WHERE owner = ?", (own,)).fetchone()
    d = dict(row)
    d["enabled"] = bool(d["enabled"])
    return d


def update_paper_config(owner: str, updates: dict) -> dict:
    acc = ensure_paper_account(owner)
    enabled = bool(updates.get("enabled", acc["enabled"]))
    tf = str(updates.get("timeframe", acc["timeframe"])).lower()
    if tf not in ("1h", "1d"):
        tf = "1d"
    order_size = max(50.0, min(100000.0, float(updates.get("order_size_usd", acc["order_size_usd"]))))
    max_pos = max(1, min(20, int(updates.get("max_positions", acc["max_positions"]))))
    sl = max(0.5, min(50.0, float(updates.get("stop_loss_pct", acc["stop_loss_pct"]))))
    tp = max(0.5, min(200.0, float(updates.get("take_profit_pct", acc["take_profit_pct"]))))
    comm = max(0.0, min(2.0, float(updates.get("commission_pct", acc["commission_pct"]))))
    dll = max(1.0, min(50.0, float(updates.get("daily_loss_limit_pct", acc["daily_loss_limit_pct"]))))
    now = _now_iso()

    with get_conn() as conn:
        conn.execute(
            """
            UPDATE paper_accounts
            SET enabled = ?, timeframe = ?, order_size_usd = ?, max_positions = ?,
                stop_loss_pct = ?, take_profit_pct = ?, commission_pct = ?,
                daily_loss_limit_pct = ?, updated_at = ?
            WHERE owner = ?
            """,
            (1 if enabled else 0, tf, order_size, max_pos, sl, tp, comm, dll, now, acc["owner"]),
        )
    return ensure_paper_account(owner)


def reset_paper_account(owner: str, initial_cash: float = 10000.0) -> dict:
    own = (owner or "admin").strip().lower()
    cap = max(100.0, min(1000000.0, float(initial_cash or 10000.0)))
    ensure_paper_account(own)
    now = _now_iso()
    with get_conn() as conn:
        conn.execute("DELETE FROM paper_positions WHERE owner = ?", (own,))
        conn.execute("DELETE FROM paper_trades WHERE owner = ?", (own,))
        conn.execute(
            """
            UPDATE paper_accounts
            SET initial_cash = ?, cash = ?, last_run_at = ?, last_note = ?, updated_at = ?
            WHERE owner = ?
            """,
            (cap, cap, now, f"Hesap sıfırlandı (${cap:,.2f})", now, own),
        )
    return get_paper_summary(own)


def _execute_buy(conn, acc: dict, symbol: str, price: float, amount_usd: float, reason: str, signal_score: float | None = None) -> bool:
    sym = symbol.upper().strip()
    if price <= 0 or amount_usd <= 0:
        return False
    cur_cash = float(acc["cash"])
    spend = min(amount_usd, cur_cash)
    if spend < 20.0:
        return False
    existing = conn.execute(
        "SELECT id FROM paper_positions WHERE owner = ? AND symbol = ?",
        (acc["owner"], sym),
    ).fetchone()
    if existing:
        return False

    comm_rate = float(acc["commission_pct"]) / 100.0
    fee = spend * comm_rate
    net_usd = spend - fee
    qty = net_usd / price
    stop_price = price * (1.0 - float(acc["stop_loss_pct"]) / 100.0)
    target_price = price * (1.0 + float(acc["take_profit_pct"]) / 100.0)
    now = _now_iso()

    conn.execute(
        """
        INSERT INTO paper_positions (
            owner, symbol, quantity, entry_price, cost_usd, fee_paid,
            stop_price, target_price, signal_score, reason, opened_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (acc["owner"], sym, qty, price, spend, fee, stop_price, target_price, signal_score, reason, now),
    )
    conn.execute(
        """
        INSERT INTO paper_trades (
            owner, symbol, side, quantity, price, gross_usd, fee_usd,
            realized_pnl, reason, created_at
        ) VALUES (?, ?, 'BUY', ?, ?, ?, ?, NULL, ?, ?)
        """,
        (acc["owner"], sym, qty, price, spend, fee, reason, now),
    )
    new_cash = cur_cash - spend
    conn.execute("UPDATE paper_accounts SET cash = ?, updated_at = ? WHERE owner = ?", (new_cash, now, acc["owner"]))
    acc["cash"] = new_cash
    return True


def _execute_sell(conn, acc: dict, pos_row, price: float, reason: str) -> float:
    qty = float(pos_row["quantity"])
    cost_usd = float(pos_row["cost_usd"])
    comm_rate = float(acc["commission_pct"]) / 100.0
    gross = qty * price
    fee = gross * comm_rate
    proceeds = gross - fee
    pnl = proceeds - cost_usd
    now = _now_iso()

    conn.execute("DELETE FROM paper_positions WHERE id = ? AND owner = ?", (pos_row["id"], acc["owner"]))
    conn.execute(
        """
        INSERT INTO paper_trades (
            owner, symbol, side, quantity, price, gross_usd, fee_usd,
            realized_pnl, reason, created_at
        ) VALUES (?, ?, 'SELL', ?, ?, ?, ?, ?, ?, ?)
        """,
        (acc["owner"], pos_row["symbol"], qty, price, gross, fee, pnl, reason, now),
    )
    new_cash = float(acc["cash"]) + proceeds
    conn.execute("UPDATE paper_accounts SET cash = ?, updated_at = ? WHERE owner = ?", (new_cash, now, acc["owner"]))
    acc["cash"] = new_cash
    return pnl


def manual_paper_buy(owner: str, symbol: str, amount_usd: float) -> tuple[bool, str]:
    acc = ensure_paper_account(owner)
    sym = (symbol or "").upper().strip()
    price = get_latest_price_value(sym)
    if not price or price <= 0:
        return False, f"'{sym}' için canlı fiyat bulunamadı."
    if amount_usd <= 0:
        return False, "Tutar sıfırdan büyük olmalıdır."
    with get_conn() as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM paper_positions WHERE owner = ?", (acc["owner"],)).fetchone()[0]
        if cnt >= int(acc["max_positions"]):
            return False, f"Maksimum açık pozisyon limitine ({acc['max_positions']}) ulaşıldı."
        ok = _execute_buy(conn, acc, sym, float(price), float(amount_usd), "Manuel Alım")
        if not ok:
            return False, "Yetersiz sanal nakit veya bu coin zaten portföyde açık."
    return True, f"{sym} sanal olarak alındı (${amount_usd:,.2f})."


def manual_paper_sell(owner: str, symbol: str) -> tuple[bool, str]:
    acc = ensure_paper_account(owner)
    sym = (symbol or "").upper().strip()
    price = get_latest_price_value(sym)
    if not price or price <= 0:
        return False, f"'{sym}' için canlı fiyat bulunamadı."
    with get_conn() as conn:
        pos = conn.execute(
            "SELECT * FROM paper_positions WHERE owner = ? AND symbol = ?",
            (acc["owner"], sym),
        ).fetchone()
        if not pos:
            return False, f"'{sym}' için açık sanal pozisyon bulunamadı."
        pnl = _execute_sell(conn, acc, pos, float(price), "Manuel Satış")
    return True, f"{sym} kapatıldı (K/Z: {pnl:+,.2f} $)."


def run_paper_cycle(owner: str, force: bool = False) -> dict:
    """
    Tek bir otomatik sanal işlem turu çalıştırır:
      1. Stop-Loss, Take-Profit ve SATILIR sinyali olan pozisyonları kapatır.
      2. Günlük zarar limiti (kill-switch) aşılmadıysa en yüksek skorlu ALINIR coinlerini açar.
    """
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

    with get_conn() as conn:
        positions = conn.execute("SELECT * FROM paper_positions WHERE owner = ?", (acc["owner"],)).fetchall()
        # 1) Açık pozisyon çıkış kontrolleri
        for pos in positions:
            sym = pos["symbol"]
            price = get_latest_price_value(sym)
            if not price or price <= 0:
                continue
            price = float(price)
            sig = sig_map.get(sym)
            sell_reason = None
            if pos["stop_price"] and price <= float(pos["stop_price"]):
                sell_reason = "Stop-Loss"
            elif pos["target_price"] and price >= float(pos["target_price"]):
                sell_reason = "Take-Profit"
            elif sig and sig.get("action") == "sell":
                sell_reason = f"SATILIR sinyali ({tf})"
            if sell_reason:
                pnl = _execute_sell(conn, acc, pos, price, sell_reason)
                closed.append({"symbol": sym, "reason": sell_reason, "pnl": round(pnl, 2)})

        # 2) Günlük zarar limiti (kill-switch)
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
            note_parts.append(f"Kill-Switch aktif (günlük K/Z {today_pnl:+.2f} $)")
        else:
            # 3) Yeni ALINIR sinyalleri
            open_rows = conn.execute("SELECT symbol FROM paper_positions WHERE owner = ?", (acc["owner"],)).fetchall()
            open_syms = {r["symbol"] for r in open_rows}
            open_cnt = len(open_syms)
            buy_cands = sorted(
                [x for x in scan_all if x.get("action") == "buy" and x["symbol"] not in open_syms],
                key=lambda x: float(x.get("score") or 0),
                reverse=True,
            )
            for cand in buy_cands:
                if open_cnt >= int(acc["max_positions"]):
                    break
                if float(acc["cash"]) < 25.0:
                    break
                sym = cand["symbol"]
                price = get_latest_price_value(sym)
                if not price or price <= 0:
                    continue
                ok = _execute_buy(
                    conn,
                    acc,
                    sym,
                    float(price),
                    float(acc["order_size_usd"]),
                    f"ALINIR sinyali ({tf})",
                    signal_score=float(cand.get("score") or 0),
                )
                if ok:
                    open_cnt += 1
                    opened.append({"symbol": sym, "price": round(float(price), 6), "score": cand.get("score")})

        now = _now_iso()
        if closed:
            note_parts.append(f"{len(closed)} satış")
        if opened:
            note_parts.append(f"{len(opened)} alım")
        if not note_parts:
            note_parts.append(f"Kontrol edildi ({tf}) — yeni işlem koşulu oluşmadı")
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


def get_paper_summary(owner: str) -> dict:
    acc = ensure_paper_account(owner)
    with get_conn() as conn:
        pos_rows = conn.execute(
            "SELECT * FROM paper_positions WHERE owner = ? ORDER BY opened_at DESC",
            (acc["owner"],),
        ).fetchall()
        trade_rows = conn.execute(
            "SELECT * FROM paper_trades WHERE owner = ? ORDER BY id DESC LIMIT 40",
            (acc["owner"],),
        ).fetchall()
        stats_row = conn.execute(
            """
            SELECT
                COUNT(*) AS closed_count,
                SUM(CASE WHEN realized_pnl > 0 THEN 1 ELSE 0 END) AS win_count,
                COALESCE(SUM(realized_pnl), 0) AS realized_total,
                COALESCE(SUM(fee_usd), 0) AS total_fees
            FROM paper_trades
            WHERE owner = ? AND side = 'SELL'
            """,
            (acc["owner"],),
        ).fetchone()
        all_fees_row = conn.execute(
            "SELECT COALESCE(SUM(fee_usd), 0) AS f FROM paper_trades WHERE owner = ?",
            (acc["owner"],),
        ).fetchone()

    positions = []
    pos_value_total = 0.0
    unrealized_total = 0.0
    for r in pos_rows:
        p = dict(r)
        live = get_latest_price_value(p["symbol"]) or p["entry_price"]
        live = float(live)
        mkt_val = float(p["quantity"]) * live
        unrl = mkt_val - float(p["cost_usd"])
        unrl_pct = (unrl / float(p["cost_usd"]) * 100.0) if float(p["cost_usd"]) > 0 else 0.0
        pos_value_total += mkt_val
        unrealized_total += unrl
        p["live_price"] = live
        p["market_value"] = round(mkt_val, 2)
        p["unrealized_pnl"] = round(unrl, 2)
        p["unrealized_pct"] = round(unrl_pct, 2)
        positions.append(p)

    cash = float(acc["cash"])
    initial = float(acc["initial_cash"])
    total_equity = cash + pos_value_total
    net_pnl = total_equity - initial
    net_pnl_pct = (net_pnl / initial * 100.0) if initial > 0 else 0.0
    closed_cnt = int(stats_row["closed_count"] or 0)
    win_cnt = int(stats_row["win_count"] or 0)

    return {
        "config": acc,
        "kpis": {
            "total_equity": round(total_equity, 2),
            "cash": round(cash, 2),
            "positions_value": round(pos_value_total, 2),
            "initial_cash": round(initial, 2),
            "net_pnl": round(net_pnl, 2),
            "net_pnl_pct": round(net_pnl_pct, 2),
            "unrealized_pnl": round(unrealized_total, 2),
            "realized_pnl": round(float(stats_row["realized_total"] or 0.0), 2),
            "total_fees": round(float(all_fees_row["f"] or 0.0), 2),
            "closed_trades": closed_cnt,
            "win_trades": win_cnt,
            "win_rate_pct": round((win_cnt / closed_cnt * 100.0), 1) if closed_cnt > 0 else 0.0,
        },
        "positions": positions,
        "trades": [dict(t) for t in trade_rows],
    }
