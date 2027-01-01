# -*- coding: utf-8 -*-
"""
Fiyat ve % Değişim Alarm Kontrol + Windows Toast & Telegram Bildirim Motoru.
"""
import json
import subprocess
import threading
import urllib.request
from datetime import datetime, timezone

from db import get_conn, get_settings, mark_alarm_triggered

RECENT_ALERTS: list[dict] = []
_ALERTS_LOCK = threading.Lock()


def _escape_ps(s: str) -> str:
    return str(s or "").replace("'", "''").replace('"', "'")


def send_windows_toast(title: str, body: str) -> None:
    """Ek paket gerektirmeden Windows masaüstü bildirimi gönderir."""
    t_esc = _escape_ps(title)
    b_esc = _escape_ps(body)
    ps_script = f"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml('<toast><visual><binding template="ToastGeneric"><text>{t_esc}</text><text>{b_esc}</text></binding></visual></toast>')
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("Piyasa Takip").Show($toast)
"""
    def _run():
        try:
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.run(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
                creationflags=creationflags,
            )
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


def send_telegram_message(token: str, chat_id: str, text: str) -> tuple[bool, str]:
    tok = (token or "").strip()
    cid = (chat_id or "").strip()
    if not tok or not cid:
        return False, "Telegram Token veya Chat ID boş."
    url = f"https://api.telegram.org/bot{tok}/sendMessage"
    payload = json.dumps({"chat_id": cid, "text": text}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            if 200 <= resp.status < 300:
                return True, "Telegram mesajı gönderildi."
            return False, f"HTTP {resp.status}"
    except Exception as exc:
        return False, str(exc)


def _condition_text(cond: str, target: float, currency: str) -> str:
    unit = "₺" if currency == "TRY" else ("$" if currency == "USD" else "")
    if cond == "above":
        return f"≥ {target:,.4g} {unit}".strip()
    if cond == "below":
        return f"≤ {target:,.4g} {unit}".strip()
    if cond == "pct_up":
        return f"günlük ≥ +%{target:.2f}"
    if cond == "pct_down":
        return f"günlük ≤ -%{abs(target):.2f}"
    return f"{cond} {target}"


def check_alarms() -> list[dict]:
    """Aktif tüm alarmları güncel fiyatlarla kontrol eder, tetiklenenleri bildirir."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT al.id, al.symbol, al.condition, al.target_value, al.note,
                   a.name AS asset_name, a.currency,
                   p.price, p.change_pct
            FROM alarms al
            LEFT JOIN assets a ON UPPER(al.symbol) = UPPER(a.symbol)
            LEFT JOIN latest_prices p ON UPPER(al.symbol) = UPPER(p.symbol)
            WHERE al.active = 1 AND p.price IS NOT NULL
            """
        ).fetchall()

    if not rows:
        return []

    settings = get_settings()
    now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    fired = []

    for r in rows:
        price = float(r["price"])
        chg = float(r["change_pct"]) if r["change_pct"] is not None else 0.0
        cond = r["condition"]
        target = float(r["target_value"])

        hit = False
        if cond == "above" and price >= target:
            hit = True
        elif cond == "below" and price <= target:
            hit = True
        elif cond == "pct_up" and chg >= abs(target):
            hit = True
        elif cond == "pct_down" and chg <= -abs(target):
            hit = True

        if not hit:
            continue

        mark_alarm_triggered(r["id"], price, now_iso)
        curr = r["currency"] or ""
        cond_txt = _condition_text(cond, target, curr)
        title = f"Alarm: {r['symbol']}"
        msg = f"{r['asset_name'] or r['symbol']} hedefe ulaştı ({cond_txt}). Güncel: {price:,.4g} {curr}"
        if r["note"]:
            msg += f" — {r['note']}"

        if settings["windows_toast"]:
            send_windows_toast(title, msg)
        if settings["telegram_enabled"] and settings["telegram_token"] and settings["telegram_chat_id"]:
            threading.Thread(
                target=send_telegram_message,
                args=(settings["telegram_token"], settings["telegram_chat_id"], f"🔔 {title}\n{msg}"),
                daemon=True,
            ).start()

        event = {
            "id": r["id"],
            "symbol": r["symbol"],
            "title": title,
            "message": msg,
            "price": price,
            "triggered_at": now_iso,
        }
        fired.append(event)

    if fired:
        with _ALERTS_LOCK:
            base = max((a.get("_seq", 0) for a in RECENT_ALERTS), default=0)
            for ev in fired:
                base += 1
                ev["_seq"] = base
            RECENT_ALERTS.extend(fired)
            if len(RECENT_ALERTS) > 30:
                del RECENT_ALERTS[:-30]

    return fired


def pop_recent_alerts_since(last_id_seen: int) -> tuple[list[dict], int]:
    """İstemciye henüz görülmemiş tetiklenen alarm olaylarını döndürür."""
    with _ALERTS_LOCK:
        # monoton artan basit sayaç yerine list indeks + id kombinasyonu
        new_items = [a for a in RECENT_ALERTS if a.get("_seq", 0) > last_id_seen]
        latest_seq = max((a.get("_seq", 0) for a in RECENT_ALERTS), default=last_id_seen)
    return new_items, latest_seq


def push_alert_seq(events: list[dict]) -> None:
    if not events:
        return
    with _ALERTS_LOCK:
        base = max((a.get("_seq", 0) for a in RECENT_ALERTS), default=0)
        for ev in events:
            if "_seq" not in ev:
                base += 1
                ev["_seq"] = base


def push_custom_alert(
    title: str,
    message: str,
    symbol: str = "",
    price: float | None = None,
    kind: str = "opportunity",
    meta: dict | None = None,
    send_external: bool = True,
) -> dict:
    """Tarayıcı/mobil canlı bildirim kuyruğuna (ve açıksa Telegram/Toast'a) anlık bildirim ekler."""
    now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    ev = {
        "id": f"{kind}-{symbol}-{int(datetime.now(timezone.utc).timestamp())}",
        "kind": kind,
        "symbol": symbol,
        "title": title,
        "message": message,
        "price": price,
        "meta": meta or {},
        "triggered_at": now_iso,
    }
    with _ALERTS_LOCK:
        base = max((a.get("_seq", 0) for a in RECENT_ALERTS), default=0)
        ev["_seq"] = base + 1
        RECENT_ALERTS.append(ev)
        if len(RECENT_ALERTS) > 40:
            del RECENT_ALERTS[:-40]

    if send_external:
        try:
            settings = get_settings()
            if settings.get("windows_toast"):
                send_windows_toast(title, message)
            if settings.get("telegram_enabled") and settings.get("telegram_token") and settings.get("telegram_chat_id"):
                icon = "🟢" if kind == "opportunity" else ("🤖" if kind == "bot" else "🔔")
                threading.Thread(
                    target=send_telegram_message,
                    args=(settings["telegram_token"], settings["telegram_chat_id"], f"{icon} {title}\n{message}"),
                    daemon=True,
                ).start()
        except Exception:
            pass
    return ev
