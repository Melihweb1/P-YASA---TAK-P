# -*- coding: utf-8 -*-
"""
Yüksek Güvenlikli Yerel & Mobil HTTP API Sunucusu (0.0.0.0:8080).
Güvenlik katmanları:
  - scrypt parola doğrulama + AES-256-GCM disk içi şifreleme
  - HttpOnly + SameSite=Strict oturum çerezleri (DB'de yalnızca SHA-256 özeti)
  - 5 hatalı denemede 5 dakikalık IP bazlı brute-force kilidi (HTTP 429)
  - Same-Origin CSRF doğrulaması (POST/DELETE)
  - Strict güvenlik başlıkları (CSP, X-Frame-Options: DENY, nosniff, Referrer-Policy)
"""
import gzip
import http.cookies
import json
import mimetypes
import os
import socket
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from alarms import check_alarms, pop_recent_alerts_since, send_telegram_message
from analyzer import fetch_chart_candles, run_daily_analysis
from assets import FILTER_TABS, build_catalog
from backtest import run_backtest
from coin_scanner import run_coin_scanner
from crosscheck import run_cross_check
from db import (
    add_or_update_position,
    compute_analysis_backtest,
    count_active_alarms,
    count_funds,
    create_alarm,
    create_or_update_auth_user,
    delete_alarm,
    delete_auth_user,
    delete_position,
    delete_session,
    filter_assets_list,
    get_asset_analysis,
    get_asset_history,
    get_auth_audit_logs,
    get_auth_user,
    get_conn,
    get_cross_checks_summary,
    get_fund,
    get_latest_analysis_date,
    get_latest_coin_scan,
    get_meta,
    get_meta_bundle,
    get_recent_coin_opportunities,
    get_settings,
    get_valid_session,
    get_app_kv,
    has_auth_user,
    has_daily_health_report,
    init_db,
    is_cloud_db_active,
    list_alarms,
    list_auth_users,
    list_daily_health_reports,
    list_funds,
    list_portfolio_summary,
    load_all_assets_raw,
    log_auth_event,
    query_analysis,
    query_assets,
    reset_alarm,
    revoke_all_sessions,
    save_daily_health_report,
    save_session,
    save_settings,
    set_app_kv,
    set_user_totp,
    sync_catalog,
    touch_session,
    upsert_fund,
    upsert_funds_bulk_meta,
)
from fetcher import run_crypto_fast, run_fetch
from funds import FUND_CATEGORIES, fetch_fund_live, refresh_curated_funds, sync_all_tefas_funds
from news import get_news_payload
from paper_trader import (
    _get_live_coin_price,
    _get_usd_try,
    cancel_paper_order,
    check_paper_orders_for_all_users,
    ensure_paper_account,
    get_asset_price_and_ai_verdict,
    get_paper_chart_markers,
    get_paper_leaderboard,
    get_paper_summary,
    manual_paper_buy,
    manual_paper_sell,
    place_paper_order,
    reset_paper_account,
    run_paper_cycle,
    run_paper_cycles_for_enabled_users,
    update_paper_config,
)
from security import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_HOURS,
    build_totp_uri,
    check_lockout,
    decrypt_secret,
    encrypt_secret,
    generate_totp_secret,
    hash_password,
    hash_session_token,
    new_session_token,
    record_login_failure,
    record_login_success,
    sanitize_search_query,
    sanitize_text,
    validate_password_strength,
    validate_symbol,
    verify_password,
    verify_totp_code,
)

if getattr(sys, "frozen", False):
    BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(BASE_DIR, "web")

PUBLIC_STATIC_PATHS = {"/login.html", "/manifest.json", "/sw.js", "/icon-192.png", "/icon-512.png"}

REFRESH_LOCK = threading.Lock()
CRYPTO_LOCK = threading.Lock()
STATE_LOCK = threading.Lock()
STOP_EVENT = threading.Event()
APP_READY = threading.Event()
APP_READY.set()
STARTUP_ERROR: str | None = None

AUTO_CONFIG = {
    "enabled": True,
    "full_interval_sec": 300,       # 203 varlık tam tur (~4 dk sürer) — 5 dk aralık Render CPU'yu boğmaz
    "crypto_interval_sec": 10,      # Canlı coin + sanal bot TP/SL (Render CPU ve Turso yükünü yarıya indirir)
    "crosscheck_interval_sec": 600, # 10 dk çapraz doğrulama (rate-limit koruması)
    "coin_scan_interval_sec": 300,  # 5 dk sürekli alınabilir coin fırsat taraması (1H) + 30 dk'da bir 1D
    "funds_interval_sec": 3600,
}

REFRESH_STATE = {
    "running": False,
    "crypto_running": False,
    "analysis_running": False,
    "crosscheck_running": False,
    "coin_scan_running": False,
    "funds_running": False,
    "last_result": None,
    "data_version": 1,
    "analysis_version": 1,
    "alarm_version": 1,
    "crosscheck_version": 1,
    "coin_scan_version": 1,
    "funds_version": 1,
    "next_full_ts": time.time() + AUTO_CONFIG["full_interval_sec"],
    "next_crypto_ts": time.time() + AUTO_CONFIG["crypto_interval_sec"],
    "next_crosscheck_ts": time.time() + 120,
    "next_coin_scan_ts": time.time() + 45,
    "next_funds_ts": time.time() + 90,
    "last_crypto_at": None,
    "active_port": 8080,
}


def get_lan_ips() -> list[str]:
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            ips.add(ip)
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127."):
                ips.add(ip)
    except Exception:
        pass
    return sorted(ips)


def get_public_status(last_alert_seq: int = 0) -> dict:
    now = time.time()
    new_alerts, latest_seq = pop_recent_alerts_since(last_alert_seq)
    with STATE_LOCK:
        enabled = AUTO_CONFIG["enabled"]
        full_interval = AUTO_CONFIG["full_interval_sec"]
        crypto_interval = AUTO_CONFIG["crypto_interval_sec"]
        coin_scan_interval = AUTO_CONFIG["coin_scan_interval_sec"]
        next_full_in = max(0, int(REFRESH_STATE["next_full_ts"] - now)) if enabled else None
        next_crypto_in = max(0, int(REFRESH_STATE["next_crypto_ts"] - now)) if enabled else None
        next_coin_scan_in = max(0, int(REFRESH_STATE["next_coin_scan_ts"] - now)) if enabled else None
        return {
            "running": REFRESH_STATE["running"],
            "crypto_running": REFRESH_STATE["crypto_running"],
            "analysis_running": REFRESH_STATE["analysis_running"],
            "crosscheck_running": REFRESH_STATE["crosscheck_running"],
            "coin_scan_running": REFRESH_STATE["coin_scan_running"],
            "funds_running": REFRESH_STATE["funds_running"],
            "last_result": REFRESH_STATE["last_result"],
            "last_crypto_at": REFRESH_STATE["last_crypto_at"],
            "data_version": REFRESH_STATE["data_version"],
            "analysis_version": REFRESH_STATE["analysis_version"],
            "alarm_version": REFRESH_STATE["alarm_version"],
            "crosscheck_version": REFRESH_STATE["crosscheck_version"],
            "coin_scan_version": REFRESH_STATE["coin_scan_version"],
            "funds_version": REFRESH_STATE["funds_version"],
            "new_alerts": new_alerts,
            "latest_alert_seq": latest_seq,
            "auto": {
                "enabled": enabled,
                "full_interval_sec": full_interval,
                "crypto_interval_sec": crypto_interval,
                "coin_scan_interval_sec": coin_scan_interval,
                "next_full_in_sec": next_full_in,
                "next_crypto_in_sec": next_crypto_in,
                "next_coin_scan_in_sec": next_coin_scan_in,
            },
        }


def run_full_refresh_async(reason: str = "auto") -> bool:
    with STATE_LOCK:
        if REFRESH_STATE["running"]:
            return False
        REFRESH_STATE["running"] = True

    def _worker():
        try:
            with REFRESH_LOCK:
                res = run_fetch(verbose=(reason == "manual"))
            fired = check_alarms()
            run_paper_cycles_for_enabled_users()
            with STATE_LOCK:
                REFRESH_STATE["last_result"] = res
                REFRESH_STATE["data_version"] += 1
                if fired:
                    REFRESH_STATE["alarm_version"] += 1
                REFRESH_STATE["next_full_ts"] = time.time() + AUTO_CONFIG["full_interval_sec"]
                REFRESH_STATE["next_crypto_ts"] = time.time() + AUTO_CONFIG["crypto_interval_sec"]
            _trigger_warm_assets_refresh()
            _trigger_warm_meta_refresh()
        except Exception as exc:
            with STATE_LOCK:
                REFRESH_STATE["last_result"] = {"status": "failed", "error": str(exc)}
                REFRESH_STATE["next_full_ts"] = time.time() + max(30, AUTO_CONFIG["full_interval_sec"])
        finally:
            with STATE_LOCK:
                REFRESH_STATE["running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return True


def run_crosscheck_async() -> bool:
    with STATE_LOCK:
        if REFRESH_STATE["crosscheck_running"]:
            return False
        REFRESH_STATE["crosscheck_running"] = True

    def _worker():
        try:
            run_cross_check()
            with STATE_LOCK:
                REFRESH_STATE["crosscheck_version"] += 1
                REFRESH_STATE["next_crosscheck_ts"] = time.time() + AUTO_CONFIG["crosscheck_interval_sec"]
        except Exception:
            with STATE_LOCK:
                REFRESH_STATE["next_crosscheck_ts"] = time.time() + 60
        finally:
            with STATE_LOCK:
                REFRESH_STATE["crosscheck_running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return True


_LAST_1D_SCAN_TS = 0.0


def run_coin_scan_async(notify: bool = True, force_all_tf: bool = False) -> bool:
    with STATE_LOCK:
        if REFRESH_STATE["coin_scan_running"]:
            return False
        REFRESH_STATE["coin_scan_running"] = True

    def _worker():
        global _LAST_1D_SCAN_TS
        try:
            now_t = time.time()
            need_1d = force_all_tf or (now_t - _LAST_1D_SCAN_TS) >= 1800.0
            tfs = ["1h", "1d"] if need_1d else ["1h"]
            run_coin_scanner(timeframes=tfs, notify=notify, verbose=False)
            if need_1d:
                _LAST_1D_SCAN_TS = time.time()
            run_paper_cycles_for_enabled_users()
            with STATE_LOCK:
                REFRESH_STATE["coin_scan_version"] += 1
                REFRESH_STATE["next_coin_scan_ts"] = time.time() + AUTO_CONFIG["coin_scan_interval_sec"]
        except Exception:
            with STATE_LOCK:
                REFRESH_STATE["next_coin_scan_ts"] = time.time() + 180
        finally:
            with STATE_LOCK:
                REFRESH_STATE["coin_scan_running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return True


def run_funds_refresh_async() -> bool:
    with STATE_LOCK:
        if REFRESH_STATE["funds_running"]:
            return False
        REFRESH_STATE["funds_running"] = True

    def _worker():
        try:
            refresh_curated_funds(upsert_fund, max_workers=4, verbose=False)
            with STATE_LOCK:
                REFRESH_STATE["funds_version"] += 1
                REFRESH_STATE["next_funds_ts"] = time.time() + AUTO_CONFIG["funds_interval_sec"]
        except Exception:
            with STATE_LOCK:
                REFRESH_STATE["next_funds_ts"] = time.time() + 600
        finally:
            with STATE_LOCK:
                REFRESH_STATE["funds_running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return True


def run_analysis_async() -> bool:
    with STATE_LOCK:
        if REFRESH_STATE["analysis_running"]:
            return False
        REFRESH_STATE["analysis_running"] = True

    def _worker():
        try:
            with REFRESH_LOCK:
                run_daily_analysis(verbose=False)
            with STATE_LOCK:
                REFRESH_STATE["analysis_version"] += 1
        except Exception:
            pass
        finally:
            with STATE_LOCK:
                REFRESH_STATE["analysis_running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return True


_LAST_PAPER_CRYPTO_CHECK = 0.0
_LAST_PAPER_ORDER_CHECK = 0.0
_CRYPTO_THREAD_STARTED = False


def run_crypto_refresh_sync() -> None:
    global _LAST_PAPER_CRYPTO_CHECK, _LAST_PAPER_ORDER_CHECK
    if not CRYPTO_LOCK.acquire(blocking=False):
        return
    with STATE_LOCK:
        REFRESH_STATE["crypto_running"] = True
    try:
        res = run_crypto_fast(verbose=False)
        updated = res.get("updated", 0)
        fired = check_alarms() if updated > 0 else []
        now = time.time()
        if updated > 0 and (now - _LAST_PAPER_ORDER_CHECK) >= 5.0:
            _LAST_PAPER_ORDER_CHECK = now
            try:
                check_paper_orders_for_all_users()
            except Exception:
                pass
        if updated > 0 and (now - _LAST_PAPER_CRYPTO_CHECK) >= 15.0:
            _LAST_PAPER_CRYPTO_CHECK = now
            try:
                run_paper_cycles_for_enabled_users()
            except Exception:
                pass
        with STATE_LOCK:
            if updated > 0:
                REFRESH_STATE["data_version"] += 1
                REFRESH_STATE["last_crypto_at"] = res["finished_at"]
            if fired:
                REFRESH_STATE["alarm_version"] += 1
            REFRESH_STATE["next_crypto_ts"] = time.time() + AUTO_CONFIG["crypto_interval_sec"]
        if updated > 0:
            _trigger_warm_assets_refresh()
    except Exception:
        with STATE_LOCK:
            REFRESH_STATE["next_crypto_ts"] = time.time() + AUTO_CONFIG["crypto_interval_sec"]
    finally:
        with STATE_LOCK:
            REFRESH_STATE["crypto_running"] = False
        CRYPTO_LOCK.release()


def crypto_refresh_loop() -> None:
    """Kripto fiyatlarını Yahoo/analiz kilitlerinden bağımsız olarak sürekli canlı günceller."""
    while not STOP_EVENT.is_set():
        with STATE_LOCK:
            enabled = AUTO_CONFIG["enabled"]
            interval = max(3, int(AUTO_CONFIG.get("crypto_interval_sec") or 4))
        if enabled:
            run_crypto_refresh_sync()
        if STOP_EVENT.wait(interval):
            break


def _prune_old_records() -> dict:
    """Süresi dolmuş oturumları ve gereksiz eski log satırlarını sessizce temizler."""
    stats = {"sessions": 0, "fetch_runs": 0, "audit_logs": 0, "reports": 0}
    try:
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with get_conn() as conn:
            c1 = conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (now_iso,))
            c2 = conn.execute("DELETE FROM fetch_runs WHERE id NOT IN (SELECT id FROM fetch_runs ORDER BY id DESC LIMIT 100)")
            c3 = conn.execute("DELETE FROM auth_audit_log WHERE id NOT IN (SELECT id FROM auth_audit_log ORDER BY id DESC LIMIT 200)")
            c4 = conn.execute("DELETE FROM daily_health_reports WHERE report_date NOT IN (SELECT report_date FROM daily_health_reports ORDER BY report_date DESC LIMIT 60)")
            stats["sessions"] = int(getattr(c1, "rowcount", 0) or 0)
            stats["fetch_runs"] = int(getattr(c2, "rowcount", 0) or 0)
            stats["audit_logs"] = int(getattr(c3, "rowcount", 0) or 0)
            stats["reports"] = int(getattr(c4, "rowcount", 0) or 0)
    except Exception:
        pass
    return stats


_DAILY_AUDIT_LOCK = threading.Lock()


def run_daily_health_audit(reason: str = "auto", notify_telegram: bool = True) -> dict | None:
    """
    7/24 bulut günlük sistem denetimi:
      1) Çapraz fiyat sorgulama (Binance ↔ CoinGecko, Yahoo ↔ Truncgil TR)
      2) Tüm varlık fiyat bütünlüğü (eksik / NULL / <= 0)
      3) TEFAS fonları, analiz ve coin sinyalleri tazelik kontrolü
      4) Otomatik güvenli DB temizliği (süresi dolmuş oturum & eski log satırları)
      5) Sonucu Turso `daily_health_reports` tablosuna kaydet (+ Telegram açıksa bildir)
    """
    if not _DAILY_AUDIT_LOCK.acquire(blocking=False):
        return None
    try:
        now_utc = datetime.now(timezone.utc)
        tsi_now = now_utc + timedelta(hours=3)
        report_date = tsi_now.strftime("%Y-%m-%d")
        actions_done: list[str] = []
        issues: list[str] = []

        # 1) Çapraz doğrulama
        try:
            run_cross_check()
            actions_done.append("Çapraz fiyat sorgulaması çalıştırıldı (Binance ↔ CoinGecko · Yahoo ↔ Truncgil).")
        except Exception as exc:
            issues.append(f"Çapraz doğrulama hatası: {exc}")

        # 2) Fiyat bütünlüğü, fon ve analiz kontrolleri
        total_assets = 0
        ok_assets = 0
        bad_prices = 0
        funds_count = 0
        analysis_count = 0
        cc_verified = 0
        cc_warnings = 0
        cc_divergent = 0
        warn_symbols: list[str] = []
        with get_conn() as conn:
            total_assets = int(conn.execute("SELECT COUNT(*) AS c FROM assets").fetchone()["c"])
            bad_rows = conn.execute(
                """
                SELECT a.symbol, a.currency, l.price, l.price_try
                FROM assets a
                LEFT JOIN latest_prices l ON l.symbol = a.symbol
                WHERE l.price IS NULL OR l.price <= 0
                   OR ((l.price_try IS NULL OR l.price_try <= 0) AND a.currency != 'PTS')
                """
            ).fetchall()
            bad_prices = len(bad_rows)
            ok_assets = max(0, total_assets - bad_prices)
            if bad_prices > 0:
                bad_list = ", ".join(r["symbol"] for r in bad_rows[:8])
                issues.append(f"{bad_prices} varlıkta eksik/geçersiz fiyat bulundu: {bad_list}")
            else:
                actions_done.append(f"Tüm varlık fiyatları doğrulandı ({ok_assets}/{total_assets} sağlam).")

            funds_count = int(conn.execute("SELECT COUNT(*) AS c FROM funds").fetchone()["c"])
            max_ad = conn.execute("SELECT MAX(analysis_date) AS d FROM daily_analysis").fetchone()["d"]
            if max_ad:
                analysis_count = int(conn.execute("SELECT COUNT(*) AS c FROM daily_analysis WHERE analysis_date = ?", (max_ad,)).fetchone()["c"])
            actions_done.append(f"TEFAS fon ({funds_count}) ve günlük analiz ({analysis_count}) kayıtları kontrol edildi.")

            cc_rows = conn.execute("SELECT symbol, status, diff_pct FROM cross_checks").fetchall()
            for r in cc_rows:
                if r["status"] == "verified":
                    cc_verified += 1
                elif r["status"] == "warning":
                    cc_warnings += 1
                    warn_symbols.append(f"{r['symbol']} ({float(r['diff_pct'] or 0):+.2f}%)")
                elif r["status"] == "divergent":
                    cc_divergent += 1
                    warn_symbols.append(f"{r['symbol']} SAPMA ({float(r['diff_pct'] or 0):+.2f}%)")
            if cc_divergent > 0:
                issues.append(f"Yüksek çapraz sapma: {', '.join(warn_symbols)}")
            elif cc_warnings > 0:
                issues.append(f"Küçük çapraz fiyat farkı (genelde tatil/kur makası): {', '.join(warn_symbols)}")

        # 3) Otomatik güvenli temizlik
        prune = _prune_old_records()
        cleaned_sessions = prune["sessions"]
        cleaned_logs = prune["fetch_runs"] + prune["audit_logs"] + prune["reports"]
        actions_done.append(
            f"Otomatik temizlik yapıldı: {cleaned_sessions} süresi dolmuş oturum, {prune['fetch_runs']} eski tarama, {prune['audit_logs']} eski giriş kaydı silindi."
        )

        overall = "error" if (bad_prices > 0 or cc_divergent > 0) else ("warning" if cc_warnings > 0 else "ok")
        status_label = "SORUNSUZ" if overall == "ok" else ("UYARI VAR" if overall == "warning" else "HATA VAR")
        summary_tr = (
            f"[{report_date} · {status_label}] {ok_assets}/{total_assets} varlık sağlam · "
            f"Çapraz: {cc_verified} doğrulandı, {cc_warnings} uyarı, {cc_divergent} sapma · "
            f"TEFAS: {funds_count} fon · Temizlik: {cleaned_sessions} oturum, {cleaned_logs} eski log."
        )
        report = {
            "report_date": report_date,
            "checked_at": now_utc.isoformat(timespec="seconds"),
            "overall": overall,
            "total_assets": total_assets,
            "ok_assets": ok_assets,
            "bad_prices": bad_prices,
            "cc_verified": cc_verified,
            "cc_warnings": cc_warnings,
            "cc_divergent": cc_divergent,
            "funds_count": funds_count,
            "cleaned_sessions": cleaned_sessions,
            "cleaned_logs": cleaned_logs,
            "summary_tr": summary_tr,
            "details": {
                "reason": reason,
                "actions_done": actions_done,
                "issues": issues,
                "warn_symbols": warn_symbols,
                "analysis_count": analysis_count,
                "prune": prune,
            },
        }
        save_daily_health_report(report)
        _cache_invalidate("data_health")

        # Telegram etkinse günlük özeti bildir
        if notify_telegram:
            try:
                st = get_settings(include_secrets=True)
                if st.get("telegram_enabled") and st.get("telegram_token") and st.get("telegram_chat_id"):
                    lines = [f"📊 Günlük Sistem Raporu ({report_date})", summary_tr]
                    if issues:
                        lines.append("⚠️ " + " | ".join(issues[:3]))
                    send_telegram_message(st["telegram_token"], st["telegram_chat_id"], "\n".join(lines))
            except Exception:
                pass
        return report
    finally:
        _DAILY_AUDIT_LOCK.release()


def auto_refresh_loop() -> None:
    global _CRYPTO_THREAD_STARTED
    with STATE_LOCK:
        start_crypto_thread = not _CRYPTO_THREAD_STARTED
        if start_crypto_thread:
            _CRYPTO_THREAD_STARTED = True
    if start_crypto_thread:
        threading.Thread(target=crypto_refresh_loop, daemon=True).start()

    last_checked_day = None
    last_audit_day = None
    last_prune_ts = 0.0
    while not STOP_EVENT.wait(1.0):
        now = time.time()
        tsi_now = datetime.now(timezone.utc) + timedelta(hours=3)
        today_str = tsi_now.strftime("%Y-%m-%d")

        # Saatte bir eski oturum ve log kayıtlarını temizle (DB hızlı kalsın)
        if now - last_prune_ts >= 3600:
            last_prune_ts = now
            threading.Thread(target=_prune_old_records, daemon=True).start()

        if last_checked_day != today_str and (tsi_now.hour >= 9 or get_latest_analysis_date() is None):
            if get_latest_analysis_date() != today_str:
                last_checked_day = today_str
                run_analysis_async()
            else:
                last_checked_day = today_str

        # Her sabah 09:05 TSİ sonrası (PC kapalı olsa bile bulutta!) günde 1 kez tam denetim + çapraz sorgu + temizlik + rapor
        if last_audit_day != today_str and tsi_now.hour >= 9 and tsi_now.minute >= 5:
            last_audit_day = today_str
            try:
                if not has_daily_health_report(today_str):
                    threading.Thread(target=run_daily_health_audit, kwargs={"reason": "daily_cloud"}, daemon=True).start()
            except Exception:
                pass

        should_full = False
        should_cc = False
        should_cs = False
        should_funds = False

        with STATE_LOCK:
            if not AUTO_CONFIG["enabled"]:
                continue
            if not REFRESH_STATE["funds_running"] and now >= REFRESH_STATE["next_funds_ts"]:
                should_funds = True
                REFRESH_STATE["next_funds_ts"] = now + AUTO_CONFIG["funds_interval_sec"]
            if not REFRESH_STATE["coin_scan_running"] and now >= REFRESH_STATE["next_coin_scan_ts"]:
                should_cs = True
                REFRESH_STATE["next_coin_scan_ts"] = now + AUTO_CONFIG["coin_scan_interval_sec"]
            if not REFRESH_STATE["crosscheck_running"] and now >= REFRESH_STATE["next_crosscheck_ts"]:
                should_cc = True
                REFRESH_STATE["next_crosscheck_ts"] = now + AUTO_CONFIG["crosscheck_interval_sec"]
            if not REFRESH_STATE["running"] and not REFRESH_STATE["analysis_running"] and now >= REFRESH_STATE["next_full_ts"]:
                should_full = True
                REFRESH_STATE["next_full_ts"] = now + AUTO_CONFIG["full_interval_sec"]

        if should_funds:
            run_funds_refresh_async()
        if should_cs:
            run_coin_scan_async(notify=True)
        if should_cc:
            run_crosscheck_async()
        if should_full:
            run_full_refresh_async(reason="auto")


def apply_security_headers(handler: BaseHTTPRequestHandler) -> None:
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("X-Frame-Options", "DENY")
    handler.send_header("X-XSS-Protection", "1; mode=block")
    handler.send_header("Referrer-Policy", "no-referrer")
    handler.send_header("Permissions-Policy", "geolocation=(), microphone=(), camera=(), payment=()")
    if handler.headers.get("X-Forwarded-Proto", "").lower() == "https":
        handler.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    handler.send_header(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
    )


import ipaddress as _ipaddress

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[tuple[str, str], list[float]] = {}
_RESERVED_USERNAMES = {
    "admin", "administrator", "root", "system", "support", "destek",
    "mod", "moderator", "owner", "kurucu", "api", "null", "undefined",
}
_HEAVY_API_PATHS = {
    "/api/analysis/run",
    "/api/analysis/backtest",
    "/api/backtest",
    "/api/coin-opportunities/scan",
    "/api/coin-signals/run",
    "/api/crosscheck/run",
    "/api/funds/refresh",
    "/api/paper/run",
}
_ALLOWED_ORIGINS_ENV = {
    o.strip().rstrip("/").lower()
    for o in os.environ.get("ALLOWED_ORIGINS", "").split(",")
    if o.strip()
}


def _check_rate_limit(bucket: str, ip: str, limit: int, window_sec: int) -> tuple[bool, int]:
    """Thread-safe kayan pencere (sliding-window) rate limiter -> (izin_var_mi, retry_after_sn)."""
    now = time.time()
    key = (bucket, ip or "unknown")
    with _RATE_LOCK:
        hits = [t for t in _RATE_BUCKETS.get(key, []) if now - t < window_sec]
        if len(hits) >= limit:
            _RATE_BUCKETS[key] = hits
            retry_after = max(1, int(window_sec - (now - hits[0])))
            return False, retry_after
        hits.append(now)
        _RATE_BUCKETS[key] = hits
        if len(_RATE_BUCKETS) > 4096:
            _RATE_BUCKETS.clear()
        return True, 0


def _check_register_rate(ip: str, limit: int = 5, window_sec: int = 3600) -> bool:
    ok, _ = _check_rate_limit("auth_register", ip, limit, window_sec)
    return ok


def _is_origin_allowed(origin: str, host: str) -> bool:
    """Yalnızca aynı origin, localhost veya ALLOWED_ORIGINS ortam değişkenindeki originlere izin verir."""
    if not origin:
        return True
    norm = origin.strip().rstrip("/").lower()
    parsed_o = urllib.parse.urlparse(norm)
    if parsed_o.netloc and host and parsed_o.netloc.lower() == host.lower():
        return True
    if _ALLOWED_ORIGINS_ENV and norm in _ALLOWED_ORIGINS_ENV:
        return True
    if parsed_o.hostname in ("localhost", "127.0.0.1"):
        return True
    return False


_CACHE_LOCK = threading.Lock()
_STATIC_CACHE: dict[tuple[str, float], tuple[bytes, bytes | None]] = {}
_AUTH_SESSION_CACHE: dict[str, tuple[dict | None, float]] = {}
_AUTH_USER_CACHE: dict[str, tuple[dict | None, float]] = {}
_SESSION_TOUCHED_AT: dict[str, float] = {}
_READ_CACHE: dict[tuple, tuple[object, float]] = {}
_WARM_ASSETS: dict = {"items": None, "ver": -1, "ts": 0.0, "refreshing": False}
_WARM_META: dict = {"base": None, "ts": 0.0, "refreshing": False}


def _invalidate_auth_caches() -> None:
    with _CACHE_LOCK:
        _AUTH_SESSION_CACHE.clear()
        _AUTH_USER_CACHE.clear()
        _SESSION_TOUCHED_AT.clear()


def _touch_session_async(tok_hash: str) -> None:
    now = time.time()
    with _CACHE_LOCK:
        last = _SESSION_TOUCHED_AT.get(tok_hash, 0.0)
        if now - last < 300.0:
            return
        if len(_SESSION_TOUCHED_AT) > 256:
            _SESSION_TOUCHED_AT.clear()
        _SESSION_TOUCHED_AT[tok_hash] = now

    def _w():
        try:
            touch_session(tok_hash)
        except Exception:
            pass

    threading.Thread(target=_w, daemon=True).start()


def _cached_get_session(tok_hash: str) -> dict | None:
    now = time.time()
    hit = None
    with _CACHE_LOCK:
        entry = _AUTH_SESSION_CACHE.get(tok_hash)
        if entry and entry[1] > now:
            hit = entry
    if hit is not None:
        if hit[0]:
            _touch_session_async(tok_hash)
        return hit[0]
    sess = get_valid_session(tok_hash)
    if sess:
        _touch_session_async(tok_hash)
    with _CACHE_LOCK:
        if len(_AUTH_SESSION_CACHE) > 256:
            _AUTH_SESSION_CACHE.clear()
        _AUTH_SESSION_CACHE[tok_hash] = (sess, now + (180.0 if sess else 3.0))
    return sess


def _cached_get_user(username: str) -> dict | None:
    uname = (username or "").strip().lower()
    now = time.time()
    with _CACHE_LOCK:
        hit = _AUTH_USER_CACHE.get(uname)
        if hit and hit[1] > now:
            return hit[0]
    u = get_auth_user(uname)
    with _CACHE_LOCK:
        if len(_AUTH_USER_CACHE) > 128:
            _AUTH_USER_CACHE.clear()
        _AUTH_USER_CACHE[uname] = (u, now + 180.0)
    return u


def _refresh_warm_assets_now() -> list[tuple[dict, str]]:
    with STATE_LOCK:
        ver = REFRESH_STATE["data_version"]
    items = load_all_assets_raw()
    with _CACHE_LOCK:
        _WARM_ASSETS["items"] = items
        _WARM_ASSETS["ver"] = ver
        _WARM_ASSETS["ts"] = time.time()
        _WARM_ASSETS["refreshing"] = False
    return items


def _trigger_warm_assets_refresh() -> None:
    with _CACHE_LOCK:
        if _WARM_ASSETS["refreshing"]:
            return
        _WARM_ASSETS["refreshing"] = True

    def _w():
        try:
            _refresh_warm_assets_now()
        except Exception:
            with _CACHE_LOCK:
                _WARM_ASSETS["refreshing"] = False

    threading.Thread(target=_w, daemon=True).start()


def _get_warm_assets_raw() -> list[tuple[dict, str]]:
    with STATE_LOCK:
        ver = REFRESH_STATE["data_version"]
    with _CACHE_LOCK:
        items = _WARM_ASSETS["items"]
        cached_ver = _WARM_ASSETS["ver"]
        cached_ts = _WARM_ASSETS["ts"]
    if items is not None:
        if cached_ver != ver or (time.time() - cached_ts) > 60.0:
            _trigger_warm_assets_refresh()
        return items
    return _refresh_warm_assets_now()


def _refresh_warm_meta_now() -> dict:
    base = get_meta_bundle(FILTER_TABS)
    with _CACHE_LOCK:
        _WARM_META["base"] = base
        _WARM_META["ts"] = time.time()
        _WARM_META["refreshing"] = False
    return base


def _trigger_warm_meta_refresh() -> None:
    with _CACHE_LOCK:
        if _WARM_META["refreshing"]:
            return
        _WARM_META["refreshing"] = True

    def _w():
        try:
            _refresh_warm_meta_now()
        except Exception:
            with _CACHE_LOCK:
                _WARM_META["refreshing"] = False

    threading.Thread(target=_w, daemon=True).start()


def _get_warm_meta_base() -> dict:
    with _CACHE_LOCK:
        base = _WARM_META["base"]
        ts = _WARM_META["ts"]
    if base is not None:
        if (time.time() - ts) > 45.0:
            _trigger_warm_meta_refresh()
        return base
    return _refresh_warm_meta_now()


def _cache_get(key: tuple):
    now = time.time()
    with _CACHE_LOCK:
        hit = _READ_CACHE.get(key)
        if hit and hit[1] > now:
            return hit[0]
    return None


def _cache_del(*keys: tuple) -> None:
    with _CACHE_LOCK:
        for k in keys:
            _READ_CACHE.pop(k, None)


def _cache_set(key: tuple, val, ttl_sec: float = 30.0) -> None:
    now = time.time()
    with _CACHE_LOCK:
        if len(_READ_CACHE) > 96:
            _READ_CACHE.clear()
        _READ_CACHE[key] = (val, now + ttl_sec)


def _accepts_gzip(handler: BaseHTTPRequestHandler) -> bool:
    ae = handler.headers.get("Accept-Encoding", "")
    return "gzip" in ae.lower()


def send_json(handler: BaseHTTPRequestHandler, payload: dict, status: int = 200, extra_headers: list[tuple[str, str]] | None = None) -> None:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    use_gz = len(body) >= 512 and _accepts_gzip(handler)
    out = gzip.compress(body, compresslevel=5) if use_gz else body
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
    if use_gz:
        handler.send_header("Content-Encoding", "gzip")
        handler.send_header("Vary", "Accept-Encoding")
    apply_security_headers(handler)
    if extra_headers:
        for k, v in extra_headers:
            handler.send_header(k, v)
    handler.send_header("Content-Length", str(len(out)))
    handler.end_headers()
    handler.wfile.write(out)


def read_json_body(handler: BaseHTTPRequestHandler) -> dict:
    length = int(handler.headers.get("Content-Length", "0"))
    if length <= 0 or length > 65536:
        return {}
    raw = handler.rfile.read(length).decode("utf-8", errors="replace")
    return json.loads(raw)


def serve_static(handler: BaseHTTPRequestHandler, rel_path: str, has_version: bool = False) -> None:
    clean = rel_path.lstrip("/").replace("\\", "/")
    if not clean or clean == "/":
        clean = "index.html"

    web_root = os.path.normpath(WEB_DIR)
    full_path = os.path.normpath(os.path.join(web_root, clean))
    if not (full_path == web_root or full_path.startswith(web_root + os.sep)) or not os.path.isfile(full_path):
        send_json(handler, {"error": "Dosya bulunamadı"}, status=404)
        return

    mime, _ = mimetypes.guess_type(full_path)
    compressible = False
    if full_path.endswith(".js"):
        mime = "application/javascript; charset=utf-8"
        compressible = True
    elif full_path.endswith(".css"):
        mime = "text/css; charset=utf-8"
        compressible = True
    elif full_path.endswith(".html"):
        mime = "text/html; charset=utf-8"
        compressible = True
    elif full_path.endswith(".json") or full_path.endswith(".svg"):
        mime = "application/manifest+json; charset=utf-8" if full_path.endswith(".json") else "image/svg+xml"
        compressible = True
    elif not mime:
        mime = "application/octet-stream"

    mtime = os.path.getmtime(full_path)
    ckey = (full_path, mtime)
    with _CACHE_LOCK:
        cached = _STATIC_CACHE.get(ckey)
    if cached is None:
        with open(full_path, "rb") as f:
            raw_data = f.read()
        gz_data = gzip.compress(raw_data, compresslevel=6) if (compressible and len(raw_data) >= 512) else None
        with _CACHE_LOCK:
            if len(_STATIC_CACHE) > 32:
                _STATIC_CACHE.clear()
            _STATIC_CACHE[ckey] = (raw_data, gz_data)
    else:
        raw_data, gz_data = cached

    use_gz = gz_data is not None and _accepts_gzip(handler)
    data = gz_data if use_gz else raw_data

    # ?v= sürüm parametreli CSS/JS ve ikonlar tarayıcıda önbelleklenebilir (mobil açılış çok hızlanır)
    is_cacheable = (has_version and (full_path.endswith(".js") or full_path.endswith(".css"))) or full_path.endswith((".png", ".ico"))

    handler.send_response(200)
    handler.send_header("Content-Type", mime)
    if is_cacheable:
        handler.send_header("Cache-Control", "public, max-age=604800, immutable")
    else:
        handler.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        handler.send_header("Pragma", "no-cache")
        handler.send_header("Expires", "0")
    if use_gz:
        handler.send_header("Content-Encoding", "gzip")
        handler.send_header("Vary", "Accept-Encoding")
    apply_security_headers(handler)
    handler.send_header("Content-Length", str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


_WAKING_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
  <meta name="theme-color" content="#080c12" />
  <title>Piyasa Analiz Takip — Bağlanılıyor…</title>
  <style>
    * { box-sizing: border-box; }
    html, body {
      margin: 0; padding: 0; min-height: 100vh;
      background: radial-gradient(circle at 50% 20%, rgba(240,185,11,0.12), transparent 55%), #080c12;
      color: #eaecef;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      display: grid; place-items: center;
    }
    .card {
      width: min(360px, 90vw); padding: 28px 24px; border-radius: 16px; text-align: center;
      background: linear-gradient(180deg, rgba(22,27,41,0.96), rgba(13,17,26,0.98));
      border: 1px solid rgba(255,255,255,0.12);
      box-shadow: 0 24px 60px rgba(0,0,0,0.55);
    }
    .spin {
      width: 38px; height: 38px; margin: 0 auto 16px; border-radius: 50%;
      border: 3px solid rgba(240,185,11,0.22); border-top-color: #f0b90b;
      animation: s 0.85s linear infinite;
    }
    @keyframes s { to { transform: rotate(360deg); } }
    h1 { margin: 0 0 8px; font-size: 18px; font-weight: 800; color: #fff; }
    p { margin: 0 0 18px; font-size: 13px; line-height: 1.5; color: #9aa3b2; }
    .meta { font-size: 11.5px; color: #6c7584; margin-bottom: 14px; }
    button {
      background: linear-gradient(90deg, #f0b90b, #fcd535); color: #0b0e11;
      border: none; border-radius: 10px; padding: 10px 18px;
      font-size: 13px; font-weight: 700; cursor: pointer;
    }
  </style>
</head>
<body>
  <div class="card">
    <div class="spin" aria-hidden="true"></div>
    <h1>Sunucu Hazırlanıyor…</h1>
    <p>__SUBTITLE__</p>
    <div class="meta" id="st">Bağlantı kontrol ediliyor…</div>
    <button type="button" id="retryBtn">Şimdi Yenile</button>
  </div>
  <script>
    (function () {
      var st = document.getElementById("st");
      var btn = document.getElementById("retryBtn");
      var n = 0;
      function check() {
        n++;
        if (st) st.textContent = "Bağlantı bekleniyor (deneme " + n + ")…";
        fetch("/api/ping?t=" + Date.now(), { cache: "no-store" })
          .then(function (r) { return r.ok ? r.json() : null; })
          .then(function (d) {
            if (d && d.ok && d.ready !== false) {
              window.location.replace(window.location.pathname + window.location.search);
            } else {
              setTimeout(check, 1500);
            }
          })
          .catch(function () { setTimeout(check, 2000); });
      }
      if (btn) btn.addEventListener("click", function () { window.location.reload(); });
      document.addEventListener("visibilitychange", function () { if (!document.hidden) check(); });
      setTimeout(check, 1200);
    })();
  </script>
</body>
</html>
"""


def send_waking_html(
    handler: BaseHTTPRequestHandler,
    subtitle: str = "Uygulama uyku modundan uyanıyor, birkaç saniye içinde otomatik açılacak.",
    status: int = 503,
) -> None:
    body = _WAKING_HTML_TEMPLATE.replace("__SUBTITLE__", subtitle).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
    handler.send_header("Retry-After", "2")
    apply_security_headers(handler)
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class AppHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        return

    def _client_ip(self) -> str:
        # Render/proxy arkasında sahte X-Forwarded-For başlığıyla kilit aşmayı önle:
        # önce X-Real-IP, yoksa X-Forwarded-For içinde sağdan sola ilk genel (non-private) IP
        real_ip = self.headers.get("X-Real-IP", "").strip()
        if real_ip:
            return real_ip
        parts = [p.strip() for p in self.headers.get("X-Forwarded-For", "").split(",") if p.strip()]
        for cand in reversed(parts):
            try:
                ip_obj = _ipaddress.ip_address(cand)
                if not (ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_reserved):
                    return cand
            except ValueError:
                continue
        if parts:
            return parts[-1]
        return self.client_address[0] if self.client_address else "unknown"

    def _is_https(self) -> bool:
        return self.headers.get("X-Forwarded-Proto", "").lower() == "https"

    def _get_session_token(self) -> str:
        raw_cookie = self.headers.get("Cookie", "")
        if not raw_cookie:
            return ""
        jar = http.cookies.SimpleCookie()
        try:
            jar.load(raw_cookie)
        except Exception:
            return ""
        morsel = jar.get(SESSION_COOKIE_NAME)
        return morsel.value if morsel else ""

    def _get_current_session(self) -> dict | None:
        tok = self._get_session_token()
        if not tok:
            return None
        return _cached_get_session(hash_session_token(tok))

    def _make_session_cookie(self, raw_token: str, clear: bool = False) -> tuple[str, str]:
        if clear:
            val = f"{SESSION_COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"
        else:
            val = f"{SESSION_COOKIE_NAME}={raw_token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_TTL_HOURS * 3600}"
        if self._is_https():
            val += "; Secure"
        return ("Set-Cookie", val)

    def _check_csrf(self) -> bool:
        origin = self.headers.get("Origin", "")
        host = self.headers.get("Host", "")
        return _is_origin_allowed(origin, host)

    def _apply_cors_if_allowed(self) -> bool:
        origin = self.headers.get("Origin", "")
        host = self.headers.get("Host", "")
        if not origin:
            return True
        if not _is_origin_allowed(origin, host):
            return False
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Credentials", "true")
        self.send_header("Vary", "Origin")
        return True

    def do_OPTIONS(self) -> None:
        origin = self.headers.get("Origin", "")
        host = self.headers.get("Host", "")
        if origin and not _is_origin_allowed(origin, host):
            send_json(self, {"error": "CORS origin izinli değil"}, status=403)
            return
        self.send_response(204)
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Vary", "Origin")
        apply_security_headers(self)
        self.end_headers()

    def _require_auth(self) -> dict | None:
        sess = self._get_current_session()
        if not sess:
            send_json(self, {"error": "Oturum gerekli", "auth_required": True}, status=401)
            return None
        return sess

    def _is_admin(self, sess: dict) -> bool:
        u = _cached_get_user(sess["username"])
        return bool(u and u.get("role", "admin") == "admin")

    def do_HEAD(self) -> None:
        try:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if path == "/api/ping":
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
                apply_security_headers(self)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if path in PUBLIC_STATIC_PATHS or path in ("/", "/api/auth/status"):
                status = 200 if (APP_READY.is_set() or path in PUBLIC_STATIC_PATHS) else 503
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8" if not path.startswith("/api/") else "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                if status == 503:
                    self.send_header("Retry-After", "2")
                apply_security_headers(self)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(200 if APP_READY.is_set() else 503)
            self.send_header("Cache-Control", "no-store")
            apply_security_headers(self)
            self.send_header("Content-Length", "0")
            self.end_headers()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            self._do_GET_impl(parsed, path)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except Exception as exc:
            print(f"[GET {path}] geçici hata: {exc}", flush=True)
            try:
                if path.startswith("/api/"):
                    send_json(
                        self,
                        {"error": "Sunucu geçici olarak meşgul, lütfen kısa süre bekleyin.", "retry": True},
                        status=503,
                        extra_headers=[("Retry-After", "2")],
                    )
                else:
                    send_waking_html(
                        self,
                        subtitle="Sunucu bağlantısı yenileniyor, sayfa birkaç saniye içinde otomatik açılacak.",
                    )
            except Exception:
                pass

    def _do_GET_impl(self, parsed, path: str) -> None:
        qs = urllib.parse.parse_qs(parsed.query)
        has_ver = "v" in qs

        # Hafif sağlık/uyanık tutma ucu (hiçbir özel veya piyasa verisi döndürmez)
        if path == "/api/ping":
            send_json(self, {
                "ok": True,
                "ready": APP_READY.is_set(),
                "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            })
            return

        # Korumasız public dosyalar (login ekranı + PWA ikonlar + SW) her zaman anında döner
        if path in PUBLIC_STATIC_PATHS:
            serve_static(self, path, has_version=has_ver)
            return

        # Veritabanı henüz başlangıç kurulumunu tamamlamadıysa bekletme ekranı / 503 dön
        if not APP_READY.is_set():
            if path.startswith("/api/"):
                send_json(
                    self,
                    {"error": "Sunucu başlatılıyor, lütfen birkaç saniye bekleyin.", "starting": True},
                    status=503,
                    extra_headers=[("Retry-After", "2")],
                )
            else:
                send_waking_html(self)
            return

        # Auth status (açık endpoint)
        if path == "/api/auth/status":
            sess = self._get_current_session()
            user = _cached_get_user(sess["username"]) if sess else None
            configured = _cache_get(("auth_configured",))
            if configured is None:
                configured = has_auth_user()
                if configured:
                    _cache_set(("auth_configured",), True, ttl_sec=60.0)
            send_json(self, {
                "configured": configured,
                "authenticated": bool(sess),
                "username": sess["username"] if sess else None,
                "role": (user.get("role", "admin") if user else None),
            })
            return

        # Ana sayfa / diğer static dosyalar: giriş yoksa login.html'e yönlendir
        if not path.startswith("/api/"):
            if not self._get_current_session():
                self.send_response(302)
                self.send_header("Location", "/login.html")
                self.send_header("Cache-Control", "no-store")
                apply_security_headers(self)
                self.end_headers()
                return
            serve_static(self, path, has_version=has_ver)
            return

        # Tüm diğer /api/* uç noktaları KİMLİK DOĞRULAMALI + rate limited
        ip = self._client_ip()
        rl_bucket = "heavy_api" if path in _HEAVY_API_PATHS else "general_api"
        rl_limit = 12 if rl_bucket == "heavy_api" else 180
        ok_rl, retry_after = _check_rate_limit(rl_bucket, ip, limit=rl_limit, window_sec=60)
        if not ok_rl:
            send_json(
                self,
                {"error": "Çok fazla istek gönderildi. Lütfen kısa süre bekleyin."},
                status=429,
                extra_headers=[("Retry-After", str(retry_after))],
            )
            return

        sess = self._require_auth()
        if not sess:
            return

        if path == "/api/admin/daily-reports":
            if not self._is_admin(sess):
                send_json(self, {"error": "Yalnızca yönetici erişebilir."}, status=403)
                return
            send_json(self, {
                "rule": get_app_kv("daily_auto_audit_rule", ""),
                "reports": list_daily_health_reports(limit=30),
            })
            return

        if path == "/api/data-health":
            if not self._is_admin(sess):
                send_json(self, {"error": "Yalnızca yönetici erişebilir."}, status=403)
                return
            cached = _cache_get(("data_health",))
            if cached is not None:
                send_json(self, cached)
                return
            now_utc = datetime.now(timezone.utc)
            tsi_now = now_utc + timedelta(hours=3)
            today_tsi = tsi_now.strftime("%Y-%m-%d")
            is_weekend = tsi_now.weekday() >= 5
            is_new_year = (tsi_now.month == 1 and tsi_now.day == 1)
            with get_conn() as conn:
                total_assets = int(conn.execute("SELECT COUNT(*) FROM assets").fetchone()[0] or 0)
                bad_prices = int(conn.execute(
                    """
                    SELECT COUNT(*) FROM assets a
                    LEFT JOIN latest_prices p ON a.symbol = p.symbol
                    WHERE p.symbol IS NULL OR p.price IS NULL OR p.price <= 0
                       OR (a.currency != 'PTS' AND (p.price_try IS NULL OR p.price_try <= 0))
                    """
                ).fetchone()[0] or 0)
                latest_p_row = conn.execute("SELECT MAX(updated_at) FROM latest_prices").fetchone()
                last_run_row = conn.execute(
                    "SELECT status, succeeded, failed, total_assets, finished_at, notes FROM fetch_runs ORDER BY id DESC LIMIT 1"
                ).fetchone()
                fund_stat = conn.execute(
                    "SELECT COUNT(*), MAX(asset_date), MAX(updated_at) FROM funds"
                ).fetchone()
                cc_rows = conn.execute(
                    "SELECT symbol, source_a, price_a, source_b, price_b, diff_pct, status, checked_at FROM cross_checks"
                ).fetchall()

            cc_total = len(cc_rows)
            cc_warns = [dict(r) for r in cc_rows if r["status"] != "verified"]
            cc_verified = cc_total - len(cc_warns)

            fund_count = int(fund_stat[0] or 0)
            fund_date = str(fund_stat[1] or "")
            fund_upd = str(fund_stat[2] or "")
            if is_new_year:
                fund_note = f"Resmi tatil (Yılbaşı) — son TEFAS tarihi: {fund_date or '—'}"
            elif is_weekend:
                fund_note = f"Hafta sonu — son TEFAS tarihi: {fund_date or '—'}"
            elif fund_date and fund_date < today_tsi:
                fund_note = f"Son açıklanan TEFAS tarihi: {fund_date}"
            else:
                fund_note = f"Güncel ({fund_date or '—'})"

            issues = []
            if bad_prices > 0:
                issues.append(f"{bad_prices} varlıkta eksik/hatalı fiyat var.")
            if cc_warns:
                w_syms = ", ".join(w["symbol"] for w in cc_warns[:5])
                issues.append(f"Çapraz doğrulama uyarısı ({len(cc_warns)}): {w_syms}")
            last_run = dict(last_run_row) if last_run_row else None
            if last_run and int(last_run.get("failed") or 0) > 0:
                issues.append(f"Son güncellemede {last_run['failed']} varlık alınamadı.")
            master_key_ok = bool(os.environ.get("PIYASA_MASTER_KEY", "").strip())
            if is_cloud_db_active() and not master_key_ok:
                issues.append("Render'da PIYASA_MASTER_KEY tanımlı değil (2FA/Telegram yeniden açmadan önce eklenmeli).")

            overall = "error" if bad_prices > 0 else ("warning" if (cc_warns or (last_run and int(last_run.get("failed") or 0) > 0)) else "ok")
            payload = {
                "checked_at": now_utc.isoformat(timespec="seconds"),
                "overall": overall,
                "cloud_db": is_cloud_db_active(),
                "master_key_env": master_key_ok,
                "total_assets": total_assets,
                "ok_assets": max(0, total_assets - bad_prices),
                "bad_prices": bad_prices,
                "latest_price_at": latest_p_row[0] if latest_p_row else None,
                "last_fetch_run": last_run,
                "funds": {
                    "count": fund_count,
                    "latest_date": fund_date,
                    "updated_at": fund_upd,
                    "note": fund_note,
                    "is_holiday_or_weekend": bool(is_weekend or is_new_year),
                },
                "cross_checks": {
                    "total": cc_total,
                    "verified": cc_verified,
                    "warnings": len(cc_warns),
                    "warning_items": cc_warns,
                },
                "issues": issues,
            }
            _cache_set(("data_health",), payload, ttl_sec=15.0)
            send_json(self, payload)
            return

        if path == "/api/meta" or path == "/api/bootstrap":
            is_admin = self._is_admin(sess)
            st = get_public_status()
            base_meta = _get_warm_meta_base()
            alarm_key = ("alarm_cnt", sess["username"], st["alarm_version"])
            alarm_cnt = _cache_get(alarm_key)
            if alarm_cnt is None:
                alarm_cnt = count_active_alarms(sess["username"])
                _cache_set(alarm_key, alarm_cnt, ttl_sec=30.0)
            last_upd = base_meta.get("last_updated")
            if st.get("last_crypto_at") and (not last_upd or st["last_crypto_at"] > last_upd):
                last_upd = st["last_crypto_at"]
            meta = {
                **base_meta,
                "last_updated": last_upd,
                "refreshing": st["running"],
                "crypto_running": st["crypto_running"],
                "analysis_running": st["analysis_running"],
                "crosscheck_running": st["crosscheck_running"],
                "coin_scan_running": st["coin_scan_running"],
                "data_version": st["data_version"],
                "analysis_version": st["analysis_version"],
                "alarm_version": st["alarm_version"],
                "crosscheck_version": st["crosscheck_version"],
                "coin_scan_version": st["coin_scan_version"],
                "auto": st["auto"],
                "active_alarm_count": alarm_cnt,
                "username": sess["username"],
                "role": "admin" if is_admin else "user",
            }
            if path == "/api/meta":
                send_json(self, meta)
                return
            items = filter_assets_list(_get_warm_assets_raw(), category="all", search="", sort_by="default", sort_dir="asc")
            send_json(self, {
                "meta": meta,
                "assets": {
                    "category": "all",
                    "q": "",
                    "count": len(items),
                    "data_version": st["data_version"],
                    "items": items,
                },
            })
            return

        if path == "/api/network":
            ips = get_lan_ips()
            port = REFRESH_STATE["active_port"]
            send_json(self, {
                "port": port,
                "local_url": f"http://127.0.0.1:{port}",
                "lan_ips": ips,
                "mobile_urls": [f"http://{ip}:{port}" for ip in ips],
            })
            return

        if path == "/api/crosscheck":
            with STATE_LOCK:
                cc_ver = REFRESH_STATE["crosscheck_version"]
                cc_run = REFRESH_STATE["crosscheck_running"]
            ckey = ("crosscheck", cc_ver)
            res = _cache_get(ckey)
            if res is None:
                res = get_cross_checks_summary()
                _cache_set(ckey, res, ttl_sec=30.0)
            send_json(self, {**res, "running": cc_run})
            return

        if path == "/api/coin-signals":
            af = qs.get("action", ["all"])[0]
            tf = qs.get("tf", ["1h"])[0]
            with STATE_LOCK:
                cs_ver = REFRESH_STATE["coin_scan_version"]
                cs_run = REFRESH_STATE["coin_scan_running"]
            ckey = ("coin_signals", cs_ver, af, tf)
            res = _cache_get(ckey)
            if res is None:
                res = get_latest_coin_scan(action_filter=af, timeframe=tf)
                _cache_set(ckey, res, ttl_sec=60.0)
            send_json(self, {**res, "running": cs_run})
            return

        if path == "/api/coin-opportunities":
            try:
                lim = max(1, min(60, int(qs.get("limit", ["25"])[0])))
            except Exception:
                lim = 25
            cat_f = sanitize_text(qs.get("category", ["all"])[0], 24).lower()
            now_t = time.time()
            with STATE_LOCK:
                cs_ver = REFRESH_STATE["coin_scan_version"]
                cs_run = REFRESH_STATE["coin_scan_running"]
                next_in = max(0, int(REFRESH_STATE["next_coin_scan_ts"] - now_t)) if AUTO_CONFIG["enabled"] else None
                iv_sec = AUTO_CONFIG["coin_scan_interval_sec"]
            live_buys = []
            seen_b = set()
            # 1) Kripto canlı ALINIR fırsatları (1h + 1d)
            if cat_f in ("all", "coin"):
                live_1h = get_latest_coin_scan(action_filter="buy", timeframe="1h").get("items", [])
                live_1d = get_latest_coin_scan(action_filter="buy", timeframe="1d").get("items", [])
                for item in sorted(live_1h + live_1d, key=lambda x: float(x.get("score") or 0), reverse=True):
                    sym_u = str(item.get("symbol") or "").upper()
                    tf_u = str(item.get("timeframe") or "1h")
                    key = (sym_u, tf_u)
                    if key in seen_b:
                        continue
                    if item.get("rsi14") is not None and float(item["rsi14"]) >= 68.0:
                        continue
                    seen_b.add(key)
                    row = dict(item)
                    row["category"] = "coin"
                    row["currency"] = "USD"
                    row["verdict"] = "ALINIR"
                    live_buys.append(row)

            # 2) BIST, Yabancı Hisse, Altın, Döviz, Endeks ALINIR fırsatları (daily_analysis)
            if cat_f != "coin":
                try:
                    da_res = query_analysis(category="all" if cat_f == "all" else cat_f, signal_filter="all", sort_by="score", sort_dir="desc")
                    for a in (da_res.get("items") or []):
                        acat = str(a.get("primary_category") or "").lower()
                        if acat == "coin":
                            continue
                        if cat_f != "all":
                            if cat_f == "yabanci" and not (acat == "yabanci" or acat.startswith("yb_")):
                                continue
                            elif cat_f != "yabanci" and acat != cat_f:
                                continue
                        sc = float(a.get("score") or 0)
                        rsi = a.get("rsi14")
                        if sc < 64.0:
                            continue
                        if rsi is not None and float(rsi) >= 68.0:
                            continue
                        sym_u = str(a.get("symbol") or "").upper()
                        key = (sym_u, "1d")
                        if key in seen_b:
                            continue
                        seen_b.add(key)
                        live_buys.append({
                            "symbol": sym_u,
                            "name": a.get("name") or sym_u,
                            "category": "yabanci" if acat.startswith("yb_") else acat,
                            "currency": a.get("currency") or "TRY",
                            "timeframe": "1d",
                            "price": a.get("price"),
                            "target_price": a.get("resistance_high") or a.get("resistance_low"),
                            "stop_price": a.get("stop_ref"),
                            "score": sc,
                            "rsi14": rsi,
                            "verdict": "ALINIR",
                            "reasons": a.get("summary_tr") or a.get("signal") or "Teknik alım bölgesi",
                        })
                except Exception:
                    pass

            live_buys.sort(key=lambda x: float(x.get("score") or 0), reverse=True)
            history = get_recent_coin_opportunities(limit=lim, category=cat_f)
            send_json(self, {
                "live_buys": live_buys[:24],
                "history": history,
                "running": cs_run,
                "interval_sec": iv_sec,
                "next_scan_in_sec": next_in,
                "coin_scan_version": cs_ver,
            })
            return

        if path == "/api/assets":
            category = sanitize_text(qs.get("category", ["all"])[0], 32)
            search = sanitize_search_query(qs.get("q", [""])[0], 80)
            sort_by = sanitize_text(qs.get("sort", ["default"])[0], 24)
            sort_dir = sanitize_text(qs.get("dir", ["asc"])[0], 8)
            with STATE_LOCK:
                ver = REFRESH_STATE["data_version"]
            items = filter_assets_list(
                _get_warm_assets_raw(),
                category=category,
                search=search,
                sort_by=sort_by,
                sort_dir=sort_dir,
            )
            payload = {"category": category, "q": search, "count": len(items), "data_version": ver, "items": items}
            send_json(self, payload)
            return

        if path == "/api/analysis":
            category = sanitize_text(qs.get("category", ["all"])[0], 32)
            search = sanitize_search_query(qs.get("q", [""])[0], 80)
            signal_f = sanitize_text(qs.get("signal", ["all"])[0], 24)
            sort_by = sanitize_text(qs.get("sort", ["score"])[0], 24)
            sort_dir = sanitize_text(qs.get("dir", ["desc"])[0], 8)
            with STATE_LOCK:
                a_ver = REFRESH_STATE["analysis_version"]
                a_run = REFRESH_STATE["analysis_running"]
            ckey = ("analysis", a_ver, category, search, signal_f, sort_by, sort_dir)
            res = _cache_get(ckey)
            if res is None:
                res = query_analysis(category=category, search=search, signal_filter=signal_f, sort_by=sort_by, sort_dir=sort_dir)
                res["backtest"] = compute_analysis_backtest()
                _cache_set(ckey, res, ttl_sec=60.0)
            send_json(self, {**res, "analysis_running": a_run})
            return

        if path == "/api/analysis/backtest":
            with STATE_LOCK:
                a_ver = REFRESH_STATE["analysis_version"]
            ckey = ("analysis_bt", a_ver)
            bt = _cache_get(ckey)
            if bt is None:
                bt = compute_analysis_backtest()
                _cache_set(ckey, bt, ttl_sec=60.0)
            send_json(self, bt)
            return

        if path.startswith("/api/analysis/"):
            symbol = validate_symbol(urllib.parse.unquote(path[len("/api/analysis/"):]))
            if not symbol:
                send_json(self, {"error": "Geçersiz sembol"}, status=400)
                return
            detail = get_asset_analysis(symbol)
            if not detail:
                send_json(self, {"error": "Analiz bulunamadı"}, status=404)
                return
            send_json(self, detail)
            return

        if path.startswith("/api/chart/"):
            symbol = validate_symbol(urllib.parse.unquote(path[len("/api/chart/"):]))
            if not symbol:
                send_json(self, {"error": "Geçersiz sembol"}, status=400)
                return
            rng = sanitize_text(qs.get("range", ["3mo"])[0], 10)
            candles = fetch_chart_candles(symbol, range_str=rng)
            analysis = get_asset_analysis(symbol)
            history_info = get_asset_history(symbol)
            if not history_info:
                send_json(self, {"error": "Varlık bulunamadı"}, status=404)
                return
            send_json(self, {"asset": history_info["asset"], "range": rng, "candles": candles, "analysis": analysis})
            return

        if path == "/api/alarms":
            is_admin = self._is_admin(sess)
            # Kullanıcı bazlı özel alarmlar; global Telegram ayarları sadece admin'e görünür
            send_json(self, {
                "items": list_alarms(owner=sess["username"]),
                "settings": get_settings(include_secrets=False) if is_admin else {"sound_enabled": True},
                "is_admin": is_admin,
            })
            return

        if path == "/api/portfolio":
            pkey = ("portfolio_summary", sess["username"])
            data = _cache_get(pkey)
            if data is None:
                data = list_portfolio_summary(owner=sess["username"])
                _cache_set(pkey, data, ttl_sec=15.0)
            send_json(self, data)
            return

        if path == "/api/admin/users":
            if not self._is_admin(sess):
                send_json(self, {"error": "Sadece yönetici erişebilir."}, status=403)
                return
            send_json(self, {"items": list_auth_users()})
            return

        if path == "/api/funds":
            category = sanitize_text(qs.get("category", ["all"])[0], 32)
            search = sanitize_search_query(qs.get("q", [""])[0], 80)
            sort_by = sanitize_text(qs.get("sort", ["investor_count"])[0], 24)
            sort_dir = sanitize_text(qs.get("dir", ["desc"])[0], 8)
            with STATE_LOCK:
                f_running = REFRESH_STATE["funds_running"]
                f_ver = REFRESH_STATE["funds_version"]
            ckey = ("funds", f_ver, category, search, sort_by, sort_dir)
            payload = _cache_get(ckey)
            if payload is None:
                items = list_funds(category=category, search=search, sort_by=sort_by, sort_dir=sort_dir)
                payload = {
                    "categories": FUND_CATEGORIES,
                    "category": category,
                    "q": search,
                    "count": len(items),
                    "total_cached": count_funds(),
                    "funds_version": f_ver,
                    "items": items,
                }
                _cache_set(ckey, payload, ttl_sec=60.0)
            send_json(self, {**payload, "running": f_running})
            return

        if path.startswith("/api/funds/"):
            raw_code = urllib.parse.unquote(path[len("/api/funds/"):]).upper().strip()
            force_live = qs.get("refresh", ["0"])[0] == "1"
            fund = None if force_live else get_fund(raw_code)
            needs_live = (
                not fund
                or fund.get("price") is None
                or not fund.get("allocations")
            )
            if needs_live:
                live = fetch_fund_live(raw_code)
                if live:
                    upsert_fund(live)
                    fund = get_fund(raw_code)
            if not fund:
                send_json(self, {"error": f"'{raw_code}' kodlu fon bulunamadı veya veri alınamadı."}, status=404)
                return
            send_json(self, {"item": fund})
            return

        if path == "/api/paper/leaderboard":
            cached_lb = _cache_get(("paper_leaderboard",))
            if cached_lb is None:
                cached_lb = get_paper_leaderboard(current_user=sess["username"])
                _cache_set(("paper_leaderboard",), cached_lb, ttl_sec=20.0)
            # Mark is_me per requester without mutating cached copy
            items = [{**x, "is_me": (x["username"] == sess["username"])} for x in cached_lb["items"]]
            send_json(self, {"items": items, "updated_at": cached_lb["updated_at"]})
            return

        if path == "/api/paper":
            pkey = ("paper_summary", sess["username"])
            data = _cache_get(pkey)
            if data is None:
                data = get_paper_summary(owner=sess["username"])
                _cache_set(pkey, data, ttl_sec=4.0)
            send_json(self, data)
            return

        if path.startswith("/api/paper/markers/"):
            sym = urllib.parse.unquote(path[len("/api/paper/markers/"):]).upper().strip()
            send_json(self, get_paper_chart_markers(owner=sess["username"], symbol=sym))
            return

        if path == "/api/paper/price":
            sym = (qs.get("symbol", [""])[0] or "").upper().strip()
            if not sym:
                send_json(self, {"error": "Sembol gerekli"}, status=400)
                return
            send_json(self, get_asset_price_and_ai_verdict(sym))
            return

        if path == "/api/news":
            cat = qs.get("category", ["all"])[0]
            force = qs.get("force", ["0"])[0] == "1"
            send_json(self, get_news_payload(category=cat, force=force))
            return

        if path == "/api/settings":
            if not self._is_admin(sess):
                send_json(self, {"error": "Sadece yönetici erişebilir."}, status=403)
                return
            send_json(self, get_settings(include_secrets=False))
            return

        if path == "/api/auth/security-info":
            is_admin = self._is_admin(sess)
            user = _cached_get_user(sess["username"])
            send_json(self, {
                "username": sess["username"],
                "role": "admin" if is_admin else "user",
                "totp_enabled": bool(user and user.get("totp_enabled")),
                "audit_logs": get_auth_audit_logs(18) if is_admin else [],
            })
            return

        if path == "/api/backtest":
            sym = qs.get("symbol", ["BTC"])[0]
            strat = qs.get("strategy", ["supertrend_ema"])[0]
            rng = qs.get("range", ["1y"])[0]
            try:
                cap = max(100.0, float(qs.get("capital", ["10000"])[0]))
            except ValueError:
                cap = 10000.0
            res = run_backtest(sym, strategy=strat, range_str=rng, capital=cap)
            send_json(self, res, status=400 if "error" in res else 200)
            return

        if path == "/api/refresh-status":
            try:
                last_seq = int(qs.get("alert_seq", ["0"])[0])
            except ValueError:
                last_seq = 0
            send_json(self, get_public_status(last_alert_seq=last_seq))
            return

        send_json(self, {"error": "Bilinmeyen endpoint"}, status=404)

    def do_POST(self) -> None:
        try:
            self._do_POST_impl()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except Exception as exc:
            print(f"[POST {self.path}] geçici hata: {exc}", flush=True)
            try:
                send_json(
                    self,
                    {"error": "Sunucu geçici olarak meşgul, lütfen birkaç saniye sonra tekrar deneyin.", "retry": True},
                    status=503,
                    extra_headers=[("Retry-After", "2")],
                )
            except Exception:
                pass

    def _do_POST_impl(self) -> None:
        if not APP_READY.is_set():
            send_json(
                self,
                {"error": "Sunucu başlatılıyor, lütfen birkaç saniye bekleyin.", "starting": True},
                status=503,
                extra_headers=[("Retry-After", "2")],
            )
            return
        if not self._check_csrf():
            send_json(self, {"error": "CSRF doğrulaması başarısız"}, status=403)
            return

        parsed = urllib.parse.urlparse(self.path)
        ip = self._client_ip()
        # Genel / ağır POST rate limitleri (kayıt/giriş kendi sıkı limitlerine ek olarak)
        if parsed.path in _HEAVY_API_PATHS:
            ok_rl, retry_after = _check_rate_limit("heavy_api", ip, limit=12, window_sec=60)
            if not ok_rl:
                send_json(self, {"error": "Analiz/işlem sınırı aşıldı. Kısa süre sonra tekrar deneyin."}, status=429, extra_headers=[("Retry-After", str(retry_after))])
                return
        elif parsed.path in ("/api/auth/login", "/api/auth/setup"):
            ok_rl, retry_after = _check_rate_limit("auth_login", ip, limit=15, window_sec=60)
            if not ok_rl:
                send_json(self, {"error": "Çok fazla giriş isteği. Bir dakika bekleyip tekrar deneyin."}, status=429, extra_headers=[("Retry-After", str(retry_after))])
                return
        elif parsed.path.startswith("/api/") and parsed.path != "/api/auth/register":
            ok_rl, retry_after = _check_rate_limit("general_api", ip, limit=180, window_sec=60)
            if not ok_rl:
                send_json(self, {"error": "Çok fazla istek gönderildi. Kısa süre bekleyin."}, status=429, extra_headers=[("Retry-After", str(retry_after))])
                return

        # İlk kurulum (yalnızca henüz kullanıcı yoksa!)
        if parsed.path == "/api/auth/setup":
            if has_auth_user():
                send_json(self, {"error": "Kurulum zaten tamamlanmış."}, status=403)
                return
            try:
                body = read_json_body(self)
                username = str(body.get("username", "admin")).strip().lower()
                password = str(body.get("password", ""))
                if not username or len(username) < 3:
                    send_json(self, {"error": "Kullanıcı adı en az 3 karakter olmalıdır."}, status=400)
                    return
                ok, msg = validate_password_strength(password)
                if not ok:
                    send_json(self, {"error": msg}, status=400)
                    return
                create_or_update_auth_user(username, hash_password(password))
                _invalidate_auth_caches()
                log_auth_event(username, ip, "setup", "ok", "İlk kurulum tamamlandı")
                raw_tok, tok_hash, exp = new_session_token()
                save_session(tok_hash, username, ip, self.headers.get("User-Agent", ""), exp)
                send_json(self, {"ok": True, "username": username}, extra_headers=[self._make_session_cookie(raw_tok)])
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        # Herkese açık yeni kullanıcı kaydı (yalnızca normal 'user' yetkisi!)
        if parsed.path == "/api/auth/register":
            lock_rem = check_lockout(ip)
            if lock_rem > 0:
                send_json(self, {"error": f"Çok fazla deneme. {lock_rem} saniye sonra tekrar deneyin."}, status=429)
                return
            if not _check_register_rate(ip, limit=5, window_sec=3600):
                send_json(self, {"error": "Bu bağlantıdan saatte en fazla 5 hesap oluşturulabilir. Lütfen daha sonra deneyin."}, status=429)
                return
            try:
                import re as _re
                body = read_json_body(self)
                username = str(body.get("username", "")).strip().lower()
                password = str(body.get("password", ""))
                password_confirm = str(body.get("password_confirm", password))
                if not _re.fullmatch(r"[a-z0-9._-]{3,24}", username):
                    send_json(self, {"error": "Kullanıcı adı 3–24 karakter olmalı (küçük harf, rakam, nokta, alt çizgi)."}, status=400)
                    return
                if username in _RESERVED_USERNAMES:
                    send_json(self, {"error": "Bu kullanıcı adı sistem tarafından ayrılmış. Başka bir ad dene."}, status=400)
                    return
                if password != password_confirm:
                    send_json(self, {"error": "Şifreler birbiriyle eşleşmiyor."}, status=400)
                    return
                ok, msg = validate_password_strength(password)
                if not ok:
                    send_json(self, {"error": msg}, status=400)
                    return
                if get_auth_user(username):
                    send_json(self, {"error": "Bu kullanıcı adı zaten alınmış. Başka bir ad dene."}, status=409)
                    return
                create_or_update_auth_user(username, hash_password(password), role="user")
                try:
                    ensure_paper_account(username)
                except Exception:
                    pass
                _invalidate_auth_caches()
                log_auth_event(username, ip, "register", "ok", "Yeni kullanıcı kaydı (user)")
                raw_tok, tok_hash, exp = new_session_token()
                save_session(tok_hash, username, ip, self.headers.get("User-Agent", ""), exp)
                send_json(self, {"ok": True, "username": username, "role": "user"}, extra_headers=[self._make_session_cookie(raw_tok)])
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        # Giriş (brute-force kilitli + opsiyonel 2FA TOTP)
        if parsed.path == "/api/auth/login":
            lock_rem = check_lockout(ip)
            if lock_rem > 0:
                send_json(self, {"error": f"Çok fazla hatalı deneme. {lock_rem} saniye sonra tekrar deneyin."}, status=429)
                return
            try:
                body = read_json_body(self)
                username = str(body.get("username", "")).strip().lower()
                password = str(body.get("password", ""))
                totp_code = str(body.get("totp_code", "")).strip()
                user = get_auth_user(username)
                if not user or not verify_password(password, user["password_hash"]):
                    rem_tries, locked_sec = record_login_failure(ip)
                    log_auth_event(username, ip, "login", "fail", "Hatalı şifre")
                    if locked_sec > 0:
                        log_auth_event(username, ip, "lockout", "blocked", f"{locked_sec}s kilit")
                        send_json(self, {"error": f"5 hatalı deneme! {locked_sec // 60} dakika kilitlendi."}, status=429)
                    else:
                        send_json(self, {"error": f"Hatalı kullanıcı adı veya şifre. Kalan deneme: {rem_tries}"}, status=401)
                    return

                # 2FA etkinse 6 haneli Authenticator kodunu doğrula
                if user.get("totp_enabled") and user.get("totp_secret_enc"):
                    if not totp_code:
                        send_json(self, {"error": "6 haneli doğrulama kodu gerekli.", "totp_required": True}, status=401)
                        return
                    secret_b32 = decrypt_secret(user["totp_secret_enc"])
                    if not verify_totp_code(secret_b32, totp_code):
                        rem_tries, locked_sec = record_login_failure(ip)
                        log_auth_event(username, ip, "login_2fa", "fail", "Geçersiz 2FA kodu")
                        send_json(self, {"error": f"Geçersiz 2FA kodu. Kalan deneme: {rem_tries}", "totp_required": True}, status=401)
                        return

                record_login_success(ip)
                log_auth_event(user["username"], ip, "login", "ok", "2FA doğrulandı" if user.get("totp_enabled") else "Şifre ile giriş")
                raw_tok, tok_hash, exp = new_session_token()
                save_session(tok_hash, user["username"], ip, self.headers.get("User-Agent", ""), exp)
                send_json(self, {"ok": True, "username": user["username"]}, extra_headers=[self._make_session_cookie(raw_tok)])
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        # Çıkış
        if parsed.path == "/api/auth/logout":
            tok = self._get_session_token()
            if tok:
                delete_session(hash_session_token(tok))
            _invalidate_auth_caches()
            send_json(self, {"ok": True}, extra_headers=[self._make_session_cookie("", clear=True)])
            return

        # Tüm diğer POST işlemleri kimlik doğrulaması ister
        sess = self._require_auth()
        if not sess:
            return

        if parsed.path == "/api/auth/change-password":
            try:
                body = read_json_body(self)
                cur_pw = str(body.get("current_password", ""))
                new_pw = str(body.get("new_password", ""))
                user = get_auth_user(sess["username"])
                if not user or not verify_password(cur_pw, user["password_hash"]):
                    send_json(self, {"error": "Mevcut şifre yanlış."}, status=400)
                    return
                ok, msg = validate_password_strength(new_pw)
                if not ok:
                    send_json(self, {"error": msg}, status=400)
                    return
                create_or_update_auth_user(sess["username"], hash_password(new_pw))
                revoke_all_sessions()
                _invalidate_auth_caches()
                raw_tok, tok_hash, exp = new_session_token()
                save_session(tok_hash, sess["username"], ip, self.headers.get("User-Agent", ""), exp)
                send_json(self, {"ok": True, "message": "Şifre güncellendi ve diğer cihazlar kapatıldı."}, extra_headers=[self._make_session_cookie(raw_tok)])
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/auth/revoke-all":
            revoke_all_sessions()
            _invalidate_auth_caches()
            log_auth_event(sess["username"], ip, "revoke_all", "ok", "Tüm oturumlar kapatıldı")
            send_json(self, {"ok": True}, extra_headers=[self._make_session_cookie("", clear=True)])
            return

        if parsed.path == "/api/auth/2fa/prepare":
            sec = generate_totp_secret()
            set_user_totp(sess["username"], encrypt_secret(sec), enabled=False)
            _invalidate_auth_caches()
            uri = build_totp_uri(sec, sess["username"])
            send_json(self, {"secret": sec, "uri": uri})
            return

        if parsed.path == "/api/auth/2fa/enable":
            try:
                body = read_json_body(self)
                code = str(body.get("code", "")).strip()
                user = get_auth_user(sess["username"])
                if not user or not user.get("totp_secret_enc"):
                    send_json(self, {"error": "Önce 2FA kurulum anahtarı oluştur."}, status=400)
                    return
                sec = decrypt_secret(user["totp_secret_enc"])
                if not verify_totp_code(sec, code):
                    send_json(self, {"error": "6 haneli kod doğrulanamadı. Telefon saatini kontrol et."}, status=400)
                    return
                set_user_totp(sess["username"], user["totp_secret_enc"], enabled=True)
                _invalidate_auth_caches()
                log_auth_event(sess["username"], ip, "2fa_enable", "ok", "TOTP 2FA etkinleştirildi")
                send_json(self, {"ok": True, "totp_enabled": True})
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/auth/2fa/disable":
            try:
                body = read_json_body(self)
                pw = str(body.get("password", ""))
                user = get_auth_user(sess["username"])
                if not user or not verify_password(pw, user["password_hash"]):
                    send_json(self, {"error": "Mevcut şifre yanlış."}, status=400)
                    return
                set_user_totp(sess["username"], None, enabled=False)
                _invalidate_auth_caches()
                log_auth_event(sess["username"], ip, "2fa_disable", "ok", "TOTP 2FA kapatıldı")
                send_json(self, {"ok": True, "totp_enabled": False})
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/crosscheck/run":
            started = run_crosscheck_async()
            send_json(self, {"started": started, "running": True}, status=202)
            return

        if parsed.path == "/api/coin-signals/run":
            started = run_coin_scan_async(notify=True, force_all_tf=True)
            send_json(self, {"started": started, "running": True}, status=202)
            return

        if parsed.path == "/api/coin-opportunities/scan":
            started = run_coin_scan_async(notify=True, force_all_tf=True)
            send_json(self, {"started": started, "running": True}, status=202)
            return

        if parsed.path == "/api/auto-config":
            try:
                body = read_json_body(self)
            except Exception:
                send_json(self, {"error": "Geçersiz JSON"}, status=400)
                return
            with STATE_LOCK:
                if "enabled" in body:
                    AUTO_CONFIG["enabled"] = bool(body["enabled"])
                if "full_interval_sec" in body:
                    try:
                        val = int(body["full_interval_sec"])
                        AUTO_CONFIG["full_interval_sec"] = max(60, min(3600, val))
                    except (TypeError, ValueError):
                        pass
                now = time.time()
                REFRESH_STATE["next_full_ts"] = now + AUTO_CONFIG["full_interval_sec"]
                REFRESH_STATE["next_crypto_ts"] = now + AUTO_CONFIG["crypto_interval_sec"]
            send_json(self, get_public_status())
            return

        if parsed.path == "/api/alarms":
            try:
                body = read_json_body(self)
                sym = str(body.get("symbol", "")).strip()
                cond = str(body.get("condition", "above")).strip()
                target = float(body.get("target_value"))
                note = str(body.get("note", ""))
                if not sym or cond not in ("above", "below", "pct_up", "pct_down"):
                    raise ValueError("Geçersiz alarm parametresi")
                item = create_alarm(sym, cond, target, note, owner=sess["username"])
                check_alarms()
                with STATE_LOCK:
                    REFRESH_STATE["alarm_version"] += 1
                send_json(self, {"item": item}, status=201)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path.startswith("/api/alarms/") and parsed.path.endswith("/reset"):
            try:
                aid = int(parsed.path[len("/api/alarms/"):-len("/reset")])
                ok = reset_alarm(aid, owner=sess["username"])
                with STATE_LOCK:
                    REFRESH_STATE["alarm_version"] += 1
                send_json(self, {"ok": ok})
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/portfolio":
            try:
                body = read_json_body(self)
                sym = str(body.get("symbol", "")).strip()
                qty = float(body.get("quantity"))
                avg = float(body.get("avg_cost"))
                note = str(body.get("note", ""))
                if not sym or qty <= 0 or avg <= 0:
                    raise ValueError("Sembol, adet ve maliyet sıfırdan büyük olmalıdır.")
                item = add_or_update_position(sym, qty, avg, note, owner=sess["username"])
                _cache_del(("portfolio_summary", sess["username"]))
                send_json(self, {"item": item}, status=201)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/admin/daily-reports/run":
            sess = self._require_auth()
            if not sess:
                return
            if not self._is_admin(sess):
                send_json(self, {"error": "Yalnızca yönetici erişebilir."}, status=403)
                return
            rep = run_daily_health_audit(reason="manual_admin", notify_telegram=False)
            if rep is None:
                send_json(self, {"error": "Günlük denetim zaten çalışıyor."}, status=409)
                return
            send_json(self, {"ok": True, "report": rep, "reports": list_daily_health_reports(limit=30)})
            return

        if parsed.path == "/api/admin/users":
            if not self._is_admin(sess):
                send_json(self, {"error": "Sadece yönetici kullanıcı ekleyebilir."}, status=403)
                return
            try:
                body = read_json_body(self)
                uname = str(body.get("username", "")).strip().lower()
                pw = str(body.get("password", ""))
                if not uname or len(uname) < 2 or not all(ch.isalnum() or ch in ("_", "-") for ch in uname):
                    send_json(self, {"error": "Geçerli bir kullanıcı adı gir (harf/rakam, min 2 karakter)."}, status=400)
                    return
                ok, msg = validate_password_strength(pw)
                if not ok:
                    send_json(self, {"error": msg}, status=400)
                    return
                create_or_update_auth_user(uname, hash_password(pw), role="user")
                _invalidate_auth_caches()
                log_auth_event(sess["username"], ip, "user_add", "ok", f"Yeni kullanıcı: {uname}")
                send_json(self, {"ok": True, "username": uname}, status=201)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/settings":
            if not self._is_admin(sess):
                send_json(self, {"error": "Sadece yönetici ayarları değiştirebilir."}, status=403)
                return
            try:
                body = read_json_body(self)
                saved = save_settings(body)
                send_json(self, saved)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/telegram/test":
            if not self._is_admin(sess):
                send_json(self, {"error": "Sadece yönetici test edebilir."}, status=403)
                return
            st = get_settings(include_secrets=True)
            ok, msg = send_telegram_message(st["telegram_token"], st["telegram_chat_id"], "🔔 Piyasa Analiz Takip: Telegram bildirimi doğrulandı!")
            send_json(self, {"ok": ok, "message": msg}, status=200 if ok else 400)
            return

        if parsed.path == "/api/analysis/run":
            started = run_analysis_async()
            send_json(self, {"started": started, "running": True}, status=202)
            return

        if parsed.path == "/api/funds/refresh":
            started = run_funds_refresh_async()
            send_json(self, {"started": started, "running": True}, status=202)
            return

        if parsed.path == "/api/paper/config":
            try:
                body = read_json_body(self)
                cfg = update_paper_config(sess["username"], body)
                _cache_del(("paper_summary", sess["username"]), ("paper_leaderboard",))
                summary = get_paper_summary(sess["username"])
                _cache_set(("paper_summary", sess["username"]), summary, ttl_sec=4.0)
                send_json(self, {"config": cfg, "summary": summary})
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/paper/run":
            try:
                res = run_paper_cycle(sess["username"], force=True)
                _cache_del(("paper_summary", sess["username"]), ("paper_leaderboard",))
                send_json(self, res)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/paper/order":
            try:
                body = read_json_body(self)
                ok, msg = place_paper_order(
                    owner=sess["username"],
                    symbol=str(body.get("symbol", "")),
                    side=str(body.get("side", "BUY")),
                    order_type=str(body.get("order_type", "MARKET")),
                    amount_try=body.get("amount_try", body.get("amount_usd")),
                    target_price=body.get("target_price"),
                    sell_pct=float(body.get("sell_pct", 100.0) or 100.0),
                    stop_price=body.get("stop_price"),
                    target_tp_price=body.get("target_tp_price"),
                    note=str(body.get("note", "")),
                )
                _cache_del(("paper_summary", sess["username"]), ("paper_leaderboard",))
                summary = get_paper_summary(sess["username"])
                _cache_set(("paper_summary", sess["username"]), summary, ttl_sec=4.0)
                send_json(self, {"ok": ok, "message": msg, "summary": summary}, status=200 if ok else 400)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/paper/buy":
            try:
                body = read_json_body(self)
                sym = str(body.get("symbol", "")).strip().upper()
                amt = float(body.get("amount_try", body.get("amount_usd", 0)))
                sp = float(body["stop_price"]) if body.get("stop_price") not in (None, "") else None
                tp = float(body["target_price"]) if body.get("target_price") not in (None, "") else None
                ok, msg = manual_paper_buy(sess["username"], sym, amt, stop_price=sp, target_price=tp)
                _cache_del(("paper_summary", sess["username"]), ("paper_leaderboard",))
                summary = get_paper_summary(sess["username"])
                _cache_set(("paper_summary", sess["username"]), summary, ttl_sec=4.0)
                send_json(self, {"ok": ok, "message": msg, "summary": summary}, status=200 if ok else 400)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/paper/sell":
            try:
                body = read_json_body(self)
                sym = str(body.get("symbol", "")).strip().upper()
                pct = float(body.get("sell_pct", 100.0) or 100.0)
                ok, msg = manual_paper_sell(sess["username"], sym, sell_pct=pct)
                _cache_del(("paper_summary", sess["username"]), ("paper_leaderboard",))
                summary = get_paper_summary(sess["username"])
                _cache_set(("paper_summary", sess["username"]), summary, ttl_sec=4.0)
                send_json(self, {"ok": ok, "message": msg, "summary": summary}, status=200 if ok else 400)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/paper/reset":
            try:
                body = read_json_body(self)
                cap = float(body.get("initial_cash", 100000))
                _cache_del(("paper_summary", sess["username"]), ("paper_leaderboard",))
                send_json(self, reset_paper_account(sess["username"], cap))
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        send_json(self, {"error": "Bilinmeyen endpoint"}, status=404)

    def do_DELETE(self) -> None:
        try:
            self._do_DELETE_impl()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except Exception as exc:
            print(f"[DELETE {self.path}] geçici hata: {exc}", flush=True)
            try:
                send_json(
                    self,
                    {"error": "Sunucu geçici olarak meşgul, lütfen birkaç saniye sonra tekrar deneyin.", "retry": True},
                    status=503,
                    extra_headers=[("Retry-After", "2")],
                )
            except Exception:
                pass

    def _do_DELETE_impl(self) -> None:
        if not APP_READY.is_set():
            send_json(
                self,
                {"error": "Sunucu başlatılıyor, lütfen birkaç saniye bekleyin.", "starting": True},
                status=503,
                extra_headers=[("Retry-After", "2")],
            )
            return
        if not self._check_csrf():
            send_json(self, {"error": "CSRF doğrulaması başarısız"}, status=403)
            return
        sess = self._require_auth()
        if not sess:
            return

        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.startswith("/api/alarms/"):
            try:
                aid = int(parsed.path[len("/api/alarms/"):])
                ok = delete_alarm(aid, owner=sess["username"])
                with STATE_LOCK:
                    REFRESH_STATE["alarm_version"] += 1
                send_json(self, {"ok": ok})
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path.startswith("/api/portfolio/"):
            try:
                pid = int(parsed.path[len("/api/portfolio/"):])
                ok = delete_position(pid, owner=sess["username"])
                _cache_del(("portfolio_summary", sess["username"]))
                send_json(self, {"ok": ok})
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path.startswith("/api/paper/orders/"):
            try:
                oid = int(parsed.path[len("/api/paper/orders/"):])
                ok, msg = cancel_paper_order(sess["username"], oid)
                _cache_del(("paper_summary", sess["username"]), ("paper_leaderboard",))
                summary = get_paper_summary(sess["username"])
                _cache_set(("paper_summary", sess["username"]), summary, ttl_sec=4.0)
                send_json(self, {"ok": ok, "message": msg, "summary": summary}, status=200 if ok else 400)
            except Exception as exc:
                send_json(self, {"error": str(exc)}, status=400)
            return

        if parsed.path.startswith("/api/admin/users/"):
            if not self._is_admin(sess):
                send_json(self, {"error": "Sadece yönetici kullanıcı silebilir."}, status=403)
                return
            uname = urllib.parse.unquote(parsed.path[len("/api/admin/users/"):]).strip().lower()
            ok = delete_auth_user(uname)
            if ok:
                _invalidate_auth_caches()
                log_auth_event(sess["username"], self._client_ip(), "user_del", "ok", f"Silindi: {uname}")
            send_json(self, {"ok": ok}, status=200 if ok else 400)
            return

        send_json(self, {"error": "Bilinmeyen endpoint"}, status=404)


class AppHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64


def _bootstrap_app() -> None:
    """Veritabanı kurulumu, katalog senkronu ve ilk veri çekimini portu bloklamadan yürütür."""
    global STARTUP_ERROR
    attempt = 0
    while not STOP_EVENT.is_set():
        attempt += 1
        try:
            init_db()
            STARTUP_ERROR = None
            APP_READY.set()
            _trigger_warm_meta_refresh()
            _trigger_warm_assets_refresh()
            try:
                setup_state = "TAMAM" if has_auth_user() else "İLK GİRİŞTE"
                print(
                    f"Güvenlik: scrypt + AES-256-GCM + HttpOnly oturum + 5 deneme/5 dk IP kilidi | Kurulum: {setup_state}",
                    flush=True,
                )
            except Exception:
                pass
            break
        except Exception as exc:
            STARTUP_ERROR = str(exc)
            wait_sec = min(5.0, 1.0 * attempt)
            print(f"[Başlatma] Veritabanı bağlantısı bekleniyor (deneme {attempt}): {exc}", flush=True)
            if STOP_EVENT.wait(wait_sec):
                return

    if STOP_EVENT.is_set():
        return

    for sc_attempt in range(1, 5):
        try:
            sync_catalog(build_catalog())
            with STATE_LOCK:
                REFRESH_STATE["data_version"] += 1
            _trigger_warm_assets_refresh()
            _trigger_warm_meta_refresh()
            break
        except Exception as exc:
            print(f"[Başlatma] Katalog senkronu yeniden deneniyor ({sc_attempt}): {exc}", flush=True)
            if STOP_EVENT.wait(min(4.0, 1.0 * sc_attempt)):
                return

    if STOP_EVENT.is_set():
        return

    scheduler = threading.Thread(target=auto_refresh_loop, daemon=True)
    scheduler.start()

    try:
        meta = _get_warm_meta_base()
        if meta.get("priced_count", 0) == 0:
            print("İlk çalıştırma: veritabanı boş, ilk piyasa verileri arka planda çekiliyor...", flush=True)
            run_fetch(verbose=True)
            with STATE_LOCK:
                REFRESH_STATE["data_version"] += 1
            _trigger_warm_assets_refresh()
            _trigger_warm_meta_refresh()
    except Exception as exc:
        print(f"[Başlatma] İlk piyasa verisi çekim uyarısı: {exc}", flush=True)


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    host = os.environ.get("PIYASA_HOST", "0.0.0.0")
    port = int(os.environ.get("PIYASA_PORT", "8080"))
    REFRESH_STATE["active_port"] = port

    APP_READY.clear()
    server = AppHTTPServer((host, port), AppHandler)
    lan_ips = get_lan_ips()
    print("Piyasa Analiz Takip (ŞİFRELİ & KORUMALI) çalışıyor:", flush=True)
    print(f"  Bilgisayar: http://127.0.0.1:{port}", flush=True)
    for ip in lan_ips:
        print(f"  Mobil (Wi-Fi): http://{ip}:{port}", flush=True)

    bootstrap_thread = threading.Thread(target=_bootstrap_app, daemon=True)
    bootstrap_thread.start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu kapatılıyor...")
    finally:
        STOP_EVENT.set()
        server.server_close()


if __name__ == "__main__":
    main()
