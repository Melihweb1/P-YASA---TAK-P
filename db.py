# -*- coding: utf-8 -*-
"""
SQLite veritabanı katmanı ve Türkçe uyumlu metin normalizasyonu.
"""
import json
import os
import sqlite3
import unicodedata
from datetime import datetime, timezone

import sys

if os.environ.get("PIYASA_DATA_DIR"):
    DATA_DIR = os.path.abspath(os.environ["PIYASA_DATA_DIR"])
    BASE_DIR = os.path.dirname(DATA_DIR)
elif getattr(sys, "frozen", False):
    exe_dir = os.path.dirname(sys.executable)
    parent_data = os.path.join(os.path.dirname(exe_dir), "data")
    if os.path.basename(exe_dir).lower() == "dist" and os.path.isfile(os.path.join(parent_data, "piyasa.db")):
        BASE_DIR = os.path.dirname(exe_dir)
        DATA_DIR = parent_data
    else:
        BASE_DIR = exe_dir
        DATA_DIR = os.path.join(exe_dir, "data")
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "piyasa.db")

TR_TRANS = str.maketrans({
    "İ": "i",
    "I": "i",
    "ı": "i",
    "Ş": "s",
    "ş": "s",
    "Ğ": "g",
    "ğ": "g",
    "Ü": "u",
    "ü": "u",
    "Ö": "o",
    "ö": "o",
    "Ç": "c",
    "ç": "c",
})


def normalize_tr(text: str) -> str:
    """Türkçe karakterleri sadeleştirip küçük harfe çevirir (arama eşleşmesi için)."""
    if not text:
        return ""
    s = text.translate(TR_TRANS).lower()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return " ".join(s.split())


def _load_turso_credentials() -> tuple[str, str]:
    url = os.environ.get("TURSO_DATABASE_URL", "").strip()
    token = os.environ.get("TURSO_AUTH_TOKEN", "").strip()
    if url and token:
        return url, token
    env_file = os.path.join(DATA_DIR, ".turso.env")
    if os.path.isfile(env_file):
        try:
            with open(env_file, "r", encoding="utf-8") as f:
                for line in f:
                    s = line.strip()
                    if not s or s.startswith("#") or "=" not in s:
                        continue
                    k, v = s.split("=", 1)
                    k, v = k.strip(), v.strip().strip('"').strip("'")
                    if k == "TURSO_DATABASE_URL" and not url:
                        url = v
                    elif k == "TURSO_AUTH_TOKEN" and not token:
                        token = v
        except Exception:
            pass
    return url, token


def is_cloud_db_active() -> bool:
    u, t = _load_turso_credentials()
    return bool(u and t)


def get_conn():
    u, t = _load_turso_credentials()
    if u and t:
        from turso_adapter import TursoConnection
        return TursoConnection(u, t)
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS assets (
                symbol TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                categories TEXT NOT NULL,
                primary_category TEXT NOT NULL,
                source TEXT NOT NULL,
                source_symbol TEXT NOT NULL,
                currency TEXT NOT NULL,
                aliases TEXT NOT NULL DEFAULT '',
                search_text TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS latest_prices (
                symbol TEXT PRIMARY KEY,
                price REAL,
                price_try REAL,
                prev_close REAL,
                change_abs REAL,
                change_pct REAL,
                day_high REAL,
                day_low REAL,
                volume REAL,
                currency TEXT,
                sparkline TEXT,
                is_calculated INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(symbol) REFERENCES assets(symbol)
            );

            CREATE TABLE IF NOT EXISTS price_history (
                symbol TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                open_price REAL,
                close_price REAL NOT NULL,
                price_try REAL,
                day_high REAL,
                day_low REAL,
                volume REAL,
                recorded_at TEXT NOT NULL,
                PRIMARY KEY (symbol, trade_date)
            );

            CREATE TABLE IF NOT EXISTS daily_analysis (
                symbol TEXT NOT NULL,
                analysis_date TEXT NOT NULL,
                price REAL,
                currency TEXT,
                score REAL,
                signal TEXT,
                signal_key TEXT,
                rsi14 REAL,
                sma20 REAL,
                sma50 REAL,
                ema12 REAL,
                ema26 REAL,
                bb_lower REAL,
                bb_upper REAL,
                atr14 REAL,
                support_low REAL,
                support_high REAL,
                resistance_low REAL,
                resistance_high REAL,
                stop_ref REAL,
                rr_ratio REAL,
                summary_tr TEXT,
                created_at TEXT NOT NULL,
                PRIMARY KEY (symbol, analysis_date)
            );

            CREATE TABLE IF NOT EXISTS fetch_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT NOT NULL,
                finished_at TEXT NOT NULL,
                total_assets INTEGER NOT NULL,
                succeeded INTEGER NOT NULL,
                failed INTEGER NOT NULL,
                status TEXT NOT NULL,
                notes TEXT
            );

            CREATE TABLE IF NOT EXISTS alarms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                condition TEXT NOT NULL,
                target_value REAL NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                active INTEGER NOT NULL DEFAULT 1,
                triggered_at TEXT,
                triggered_price REAL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS portfolio_positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                quantity REAL NOT NULL,
                avg_cost REAL NOT NULL,
                currency TEXT NOT NULL DEFAULT 'TRY',
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS daily_health_reports (
                report_date TEXT PRIMARY KEY,
                checked_at TEXT NOT NULL,
                overall TEXT NOT NULL,
                total_assets INTEGER NOT NULL DEFAULT 0,
                ok_assets INTEGER NOT NULL DEFAULT 0,
                bad_prices INTEGER NOT NULL DEFAULT 0,
                cc_verified INTEGER NOT NULL DEFAULT 0,
                cc_warnings INTEGER NOT NULL DEFAULT 0,
                cc_divergent INTEGER NOT NULL DEFAULT 0,
                funds_count INTEGER NOT NULL DEFAULT 0,
                cleaned_sessions INTEGER NOT NULL DEFAULT 0,
                cleaned_logs INTEGER NOT NULL DEFAULT 0,
                summary_tr TEXT NOT NULL,
                details_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS cross_checks (
                symbol TEXT PRIMARY KEY,
                name TEXT,
                category TEXT,
                currency TEXT,
                source_a TEXT,
                price_a REAL,
                source_b TEXT,
                price_b REAL,
                diff_pct REAL,
                status TEXT,
                checked_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS coin_signals (
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                name TEXT,
                scan_at TEXT NOT NULL,
                price REAL,
                action TEXT NOT NULL,
                verdict TEXT NOT NULL,
                score REAL,
                rsi14 REAL,
                supertrend_dir INTEGER,
                ema20 REAL,
                macd_hist REAL,
                vwap REAL,
                atr14 REAL,
                target_price REAL,
                stop_price REAL,
                reasons TEXT,
                tags_json TEXT,
                PRIMARY KEY (symbol, timeframe)
            );

            CREATE TABLE IF NOT EXISTS auth_users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                totp_secret_enc TEXT,
                totp_enabled INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS auth_audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT,
                ip TEXT,
                event TEXT NOT NULL,
                status TEXT NOT NULL,
                detail TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS auth_sessions (
                token_hash TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                ip TEXT,
                user_agent TEXT,
                created_at TEXT NOT NULL,
                last_seen_at TEXT,
                expires_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS funds (
                code TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                founder TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT 'degisken',
                price REAL,
                total_value REAL,
                investor_count INTEGER,
                market_share REAL,
                management_fee REAL,
                tax_info TEXT NOT NULL DEFAULT '',
                buy_valor INTEGER,
                sell_valor INTEGER,
                risk_level INTEGER,
                returns_json TEXT NOT NULL DEFAULT '{}',
                allocations_json TEXT NOT NULL DEFAULT '[]',
                holdings_json TEXT NOT NULL DEFAULT '[]',
                portfolio_date TEXT NOT NULL DEFAULT '',
                asset_date TEXT NOT NULL DEFAULT '',
                holdings_date TEXT NOT NULL DEFAULT '',
                tefas INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS paper_accounts (
                owner TEXT PRIMARY KEY,
                enabled INTEGER NOT NULL DEFAULT 0,
                timeframe TEXT NOT NULL DEFAULT '1d',
                initial_cash REAL NOT NULL DEFAULT 10000,
                cash REAL NOT NULL DEFAULT 10000,
                order_size_usd REAL NOT NULL DEFAULT 1000,
                max_positions INTEGER NOT NULL DEFAULT 5,
                stop_loss_pct REAL NOT NULL DEFAULT 5,
                take_profit_pct REAL NOT NULL DEFAULT 10,
                commission_pct REAL NOT NULL DEFAULT 0.1,
                daily_loss_limit_pct REAL NOT NULL DEFAULT 8,
                last_run_at TEXT,
                last_note TEXT,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS paper_positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner TEXT NOT NULL,
                symbol TEXT NOT NULL,
                quantity REAL NOT NULL,
                entry_price REAL NOT NULL,
                cost_usd REAL NOT NULL,
                fee_paid REAL NOT NULL DEFAULT 0,
                stop_price REAL,
                target_price REAL,
                signal_score REAL,
                reason TEXT,
                opened_at TEXT NOT NULL,
                UNIQUE(owner, symbol)
            );

            CREATE TABLE IF NOT EXISTS paper_trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner TEXT NOT NULL,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                quantity REAL NOT NULL,
                price REAL NOT NULL,
                gross_usd REAL NOT NULL,
                fee_usd REAL NOT NULL DEFAULT 0,
                realized_pnl REAL,
                reason TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS paper_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner TEXT NOT NULL,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                order_type TEXT NOT NULL,
                target_price REAL NOT NULL,
                amount_try REAL,
                sell_pct REAL NOT NULL DEFAULT 100,
                stop_price REAL,
                target_tp_price REAL,
                note TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'OPEN',
                filled_price REAL,
                filled_at TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS coin_opportunity_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                name TEXT,
                timeframe TEXT NOT NULL DEFAULT '1h',
                price REAL NOT NULL,
                target_price REAL,
                stop_price REAL,
                score REAL NOT NULL DEFAULT 0,
                rsi14 REAL,
                reasons TEXT,
                kind TEXT NOT NULL DEFAULT 'opportunity',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_coin_opp_created ON coin_opportunity_alerts(created_at DESC);
            """
        )
        # Eski auth_users tablosunda 2FA ve role sütunları yoksa ekle
        ucols = [r["name"] for r in conn.execute("PRAGMA table_info(auth_users)").fetchall()]
        if "totp_secret_enc" not in ucols:
            conn.execute("ALTER TABLE auth_users ADD COLUMN totp_secret_enc TEXT;")
        if "totp_enabled" not in ucols:
            conn.execute("ALTER TABLE auth_users ADD COLUMN totp_enabled INTEGER NOT NULL DEFAULT 0;")
        if "role" not in ucols:
            conn.execute("ALTER TABLE auth_users ADD COLUMN role TEXT NOT NULL DEFAULT 'admin';")

        # Eski auth_sessions tablosunda last_seen_at sütunu yoksa ekle
        scols = [r["name"] for r in conn.execute("PRAGMA table_info(auth_sessions)").fetchall()]
        if "last_seen_at" not in scols:
            conn.execute("ALTER TABLE auth_sessions ADD COLUMN last_seen_at TEXT;")

        # Eski portfolio_positions ve alarms tablolarına owner sütunu ekle
        pcols = [r["name"] for r in conn.execute("PRAGMA table_info(portfolio_positions)").fetchall()]
        if "owner" not in pcols:
            conn.execute("ALTER TABLE portfolio_positions ADD COLUMN owner TEXT NOT NULL DEFAULT 'admin';")
        acols = [r["name"] for r in conn.execute("PRAGMA table_info(alarms)").fetchall()]
        if "owner" not in acols:
            conn.execute("ALTER TABLE alarms ADD COLUMN owner TEXT NOT NULL DEFAULT 'admin';")
        # Eski paper_accounts / paper_positions tablolarına Break-Even, Trailing, Pro Bot sütunları ekle
        pa_cols = [r["name"] for r in conn.execute("PRAGMA table_info(paper_accounts)").fetchall()]
        if pa_cols:
            if "breakeven_trigger_pct" not in pa_cols:
                conn.execute("ALTER TABLE paper_accounts ADD COLUMN breakeven_trigger_pct REAL NOT NULL DEFAULT 3.0;")
            if "trailing_stop_pct" not in pa_cols:
                conn.execute("ALTER TABLE paper_accounts ADD COLUMN trailing_stop_pct REAL NOT NULL DEFAULT 3.0;")
            if "auto_orders_enabled" not in pa_cols:
                conn.execute("ALTER TABLE paper_accounts ADD COLUMN auto_orders_enabled INTEGER NOT NULL DEFAULT 1;")
            if "smart_entry_filter" not in pa_cols:
                conn.execute("ALTER TABLE paper_accounts ADD COLUMN smart_entry_filter INTEGER NOT NULL DEFAULT 1;")
            if "time_stop_min" not in pa_cols:
                conn.execute("ALTER TABLE paper_accounts ADD COLUMN time_stop_min INTEGER NOT NULL DEFAULT 60;")
            if "dca_enabled" not in pa_cols:
                conn.execute("ALTER TABLE paper_accounts ADD COLUMN dca_enabled INTEGER NOT NULL DEFAULT 1;")
            if "notify_opportunities" not in pa_cols:
                conn.execute("ALTER TABLE paper_accounts ADD COLUMN notify_opportunities INTEGER NOT NULL DEFAULT 1;")
            if "bot_scope" not in pa_cols:
                conn.execute("ALTER TABLE paper_accounts ADD COLUMN bot_scope TEXT NOT NULL DEFAULT 'all';")
        pp_cols = [r["name"] for r in conn.execute("PRAGMA table_info(paper_positions)").fetchall()]
        if pp_cols:
            if "peak_price" not in pp_cols:
                conn.execute("ALTER TABLE paper_positions ADD COLUMN peak_price REAL;")
            if "stop_mode" not in pp_cols:
                conn.execute("ALTER TABLE paper_positions ADD COLUMN stop_mode TEXT NOT NULL DEFAULT 'initial';")
            if "dca_stage" not in pp_cols:
                conn.execute("ALTER TABLE paper_positions ADD COLUMN dca_stage INTEGER NOT NULL DEFAULT 0;")
        coa_cols = [r["name"] for r in conn.execute("PRAGMA table_info(coin_opportunity_alerts)").fetchall()]
        if coa_cols:
            if "currency" not in coa_cols:
                conn.execute("ALTER TABLE coin_opportunity_alerts ADD COLUMN currency TEXT NOT NULL DEFAULT 'USD';")
            if "category" not in coa_cols:
                conn.execute("ALTER TABLE coin_opportunity_alerts ADD COLUMN category TEXT NOT NULL DEFAULT 'coin';")

        # Eski coin_signals tablosu tekil PK(symbol) ise yeni (symbol, timeframe) yapısına yükselt
        pk_cols = [
            r["name"]
            for r in sorted(
                conn.execute("PRAGMA table_info(coin_signals)").fetchall(),
                key=lambda x: x["pk"],
            )
            if r["pk"] > 0
        ]
        if pk_cols and len(pk_cols) < 2:
            conn.execute("DROP TABLE coin_signals;")
            conn.execute(
                """
                CREATE TABLE coin_signals (
                    symbol TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    name TEXT,
                    scan_at TEXT NOT NULL,
                    price REAL,
                    action TEXT NOT NULL,
                    verdict TEXT NOT NULL,
                    score REAL,
                    rsi14 REAL,
                    supertrend_dir INTEGER,
                    ema20 REAL,
                    macd_hist REAL,
                    vwap REAL,
                    atr14 REAL,
                    target_price REAL,
                    stop_price REAL,
                    reasons TEXT,
                    tags_json TEXT,
                    PRIMARY KEY (symbol, timeframe)
                );
                """
            )
        # Eski veritabanı için open_price sütunu yoksa ekle
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(price_history)").fetchall()]
        if "open_price" not in cols:
            conn.execute("ALTER TABLE price_history ADD COLUMN open_price REAL;")


def sync_catalog(catalog: list[dict]) -> None:
    """Varlık kataloğunu veritabanıyla senkronize eder."""
    rows = []
    for item in catalog:
        cats_json = json.dumps(item["categories"], ensure_ascii=False)
        search_raw = f"{item['symbol']} {item['name']} {item.get('aliases', '')}"
        rows.append((
            item["symbol"],
            item["name"],
            cats_json,
            item["primary_category"],
            item["source"],
            item["source_symbol"],
            item["currency"],
            item.get("aliases", ""),
            normalize_tr(search_raw),
        ))

    active_symbols = [item["symbol"] for item in catalog]
    with get_conn() as conn:
        if active_symbols:
            placeholders = ",".join("?" for _ in active_symbols)
            # Dinamik keşfedilen Binance coinlerini (source='binance') silme!
            conn.execute(
                f"DELETE FROM latest_prices WHERE symbol NOT IN ({placeholders}) AND symbol NOT IN (SELECT symbol FROM assets WHERE source = 'binance')",
                active_symbols,
            )
            conn.execute(
                f"DELETE FROM assets WHERE symbol NOT IN ({placeholders}) AND source != 'binance'",
                active_symbols,
            )
        conn.executemany(
            """
            INSERT INTO assets (
                symbol, name, categories, primary_category,
                source, source_symbol, currency, aliases, search_text
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol) DO UPDATE SET
                name = excluded.name,
                categories = excluded.categories,
                primary_category = excluded.primary_category,
                source = excluded.source,
                source_symbol = excluded.source_symbol,
                currency = excluded.currency,
                aliases = excluded.aliases,
                search_text = excluded.search_text
            """,
            rows,
        )


def upsert_price(
    conn: sqlite3.Connection,
    symbol: str,
    price: float,
    price_try: float | None,
    prev_close: float | None,
    day_high: float | None,
    day_low: float | None,
    volume: float | None,
    currency: str,
    sparkline: list[dict] | None,
    is_calculated: bool = False,
    updated_at: str | None = None,
) -> None:
    now_iso = updated_at or datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    today_str = now_iso[:10]

    change_abs = None
    change_pct = None
    if prev_close and prev_close > 0:
        change_abs = price - prev_close
        change_pct = (change_abs / prev_close) * 100.0

    spark_json = json.dumps(sparkline or [], ensure_ascii=False)

    conn.execute(
        """
        INSERT INTO latest_prices (
            symbol, price, price_try, prev_close, change_abs, change_pct,
            day_high, day_low, volume, currency, sparkline, is_calculated, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(symbol) DO UPDATE SET
            price = excluded.price,
            price_try = excluded.price_try,
            prev_close = excluded.prev_close,
            change_abs = excluded.change_abs,
            change_pct = excluded.change_pct,
            day_high = excluded.day_high,
            day_low = excluded.day_low,
            volume = excluded.volume,
            currency = excluded.currency,
            sparkline = excluded.sparkline,
            is_calculated = excluded.is_calculated,
            updated_at = excluded.updated_at
        """,
        (
            symbol, price, price_try, prev_close, change_abs, change_pct,
            day_high, day_low, volume, currency, spark_json, 1 if is_calculated else 0, now_iso,
        ),
    )

    # Sparkline içindeki geçmiş kapanış günlerini de toplu olarak veritabanına işle
    if sparkline:
        spark_rows = []
        for pt in sparkline:
            d = pt.get("date")
            v = pt.get("value")
            if d and v is not None:
                vf = float(v)
                spark_rows.append((symbol, d, vf, vf if currency == "TRY" else None, now_iso))
        if spark_rows:
            conn.executemany(
                """
                INSERT INTO price_history (
                    symbol, trade_date, close_price, price_try, day_high, day_low, volume, recorded_at
                ) VALUES (?, ?, ?, ?, NULL, NULL, NULL, ?)
                ON CONFLICT(symbol, trade_date) DO UPDATE SET
                    close_price = excluded.close_price,
                    recorded_at = excluded.recorded_at
                """,
                spark_rows,
            )

    # Bugünkü canlı/son anlık kaydı güncelle
    conn.execute(
        """
        INSERT INTO price_history (
            symbol, trade_date, close_price, price_try, day_high, day_low, volume, recorded_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(symbol, trade_date) DO UPDATE SET
            close_price = excluded.close_price,
            price_try = excluded.price_try,
            day_high = excluded.day_high,
            day_low = excluded.day_low,
            volume = excluded.volume,
            recorded_at = excluded.recorded_at
        """,
        (symbol, today_str, price, price_try, day_high, day_low, volume, now_iso),
    )


def get_latest_price_value(symbol: str) -> float | None:
    with get_conn() as conn:
        row = conn.execute("SELECT price FROM latest_prices WHERE symbol = ?", (symbol,)).fetchone()
    return float(row["price"]) if row and row["price"] is not None else None


def get_latest_prices_map(symbols: list[str]) -> dict[str, float]:
    clean = sorted({(s or "").upper().strip() for s in symbols if s and s.strip()})
    if not clean:
        return {}
    placeholders = ",".join("?" for _ in clean)
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT symbol, price FROM latest_prices WHERE UPPER(symbol) IN ({placeholders})",
            clean,
        ).fetchall()
    return {
        str(r["symbol"]).upper(): float(r["price"])
        for r in rows
        if r["price"] is not None
    }


def update_live_price(
    conn: sqlite3.Connection,
    symbol: str,
    price: float,
    price_try: float | None,
    prev_close: float | None,
    day_high: float | None,
    day_low: float | None,
    volume: float | None,
    currency: str,
    updated_at: str | None = None,
) -> None:
    """Mevcut sparkline grafiğini koruyarak sadece anlık fiyat alanlarını günceller."""
    now_iso = updated_at or datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    today_str = now_iso[:10]

    change_abs = None
    change_pct = None
    if prev_close and prev_close > 0:
        change_abs = price - prev_close
        change_pct = (change_abs / prev_close) * 100.0

    conn.execute(
        """
        INSERT INTO latest_prices (
            symbol, price, price_try, prev_close, change_abs, change_pct,
            day_high, day_low, volume, currency, sparkline, is_calculated, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '[]', 0, ?)
        ON CONFLICT(symbol) DO UPDATE SET
            price = excluded.price,
            price_try = excluded.price_try,
            prev_close = excluded.prev_close,
            change_abs = excluded.change_abs,
            change_pct = excluded.change_pct,
            day_high = excluded.day_high,
            day_low = excluded.day_low,
            volume = excluded.volume,
            currency = excluded.currency,
            updated_at = excluded.updated_at
        """,
        (symbol, price, price_try, prev_close, change_abs, change_pct, day_high, day_low, volume, currency, now_iso),
    )

    conn.execute(
        """
        INSERT INTO price_history (
            symbol, trade_date, close_price, price_try, day_high, day_low, volume, recorded_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(symbol, trade_date) DO UPDATE SET
            close_price = excluded.close_price,
            price_try = excluded.price_try,
            day_high = excluded.day_high,
            day_low = excluded.day_low,
            volume = excluded.volume,
            recorded_at = excluded.recorded_at
        """,
        (symbol, today_str, price, price_try, day_high, day_low, volume, now_iso),
    )


def update_live_prices_bulk(
    conn: sqlite3.Connection,
    items: list[dict],
    updated_at: str | None = None,
) -> None:
    """Birden fazla varlığın anlık fiyatlarını tek toplu SQL grubuyla günceller (Turso + SQLite hızlı)."""
    if not items:
        return
    now_iso = updated_at or datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    today_str = now_iso[:10]

    latest_rows = []
    hist_rows = []
    for it in items:
        price = float(it["price"])
        prev_close = it.get("prev_close")
        change_abs = None
        change_pct = None
        if prev_close and prev_close > 0:
            change_abs = price - prev_close
            change_pct = (change_abs / prev_close) * 100.0
        latest_rows.append((
            it["symbol"],
            price,
            it.get("price_try"),
            prev_close,
            change_abs,
            change_pct,
            it.get("day_high"),
            it.get("day_low"),
            it.get("volume"),
            it.get("currency", "USD"),
            now_iso,
        ))
        hist_rows.append((
            it["symbol"],
            today_str,
            price,
            it.get("price_try"),
            it.get("day_high"),
            it.get("day_low"),
            it.get("volume"),
            now_iso,
        ))

    conn.executemany(
        """
        INSERT INTO latest_prices (
            symbol, price, price_try, prev_close, change_abs, change_pct,
            day_high, day_low, volume, currency, sparkline, is_calculated, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '[]', 0, ?)
        ON CONFLICT(symbol) DO UPDATE SET
            price = excluded.price,
            price_try = excluded.price_try,
            prev_close = excluded.prev_close,
            change_abs = excluded.change_abs,
            change_pct = excluded.change_pct,
            day_high = excluded.day_high,
            day_low = excluded.day_low,
            volume = excluded.volume,
            currency = excluded.currency,
            updated_at = excluded.updated_at
        """,
        latest_rows,
    )
    conn.executemany(
        """
        INSERT INTO price_history (
            symbol, trade_date, close_price, price_try, day_high, day_low, volume, recorded_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(symbol, trade_date) DO UPDATE SET
            close_price = excluded.close_price,
            price_try = excluded.price_try,
            day_high = excluded.day_high,
            day_low = excluded.day_low,
            volume = excluded.volume,
            recorded_at = excluded.recorded_at
        """,
        hist_rows,
    )


def query_assets(
    category: str = "all",
    search: str = "",
    sort_by: str = "default",
    sort_dir: str = "asc",
) -> list[dict]:
    """
    KATI KATEGORİ FİLTRELEME:
    Önce seçili kategori (örn. 'bist30') filtrelenir, arama terimi YALNIZCA
    o kategorideki varlıklar içinde aranır.
    """
    norm_q = normalize_tr(search)
    cat = (category or "all").strip().lower()

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                a.symbol, a.name, a.categories, a.primary_category,
                a.source, a.currency, a.search_text,
                p.price, p.price_try, p.prev_close, p.change_abs, p.change_pct,
                p.day_high, p.day_low, p.volume, p.sparkline,
                p.is_calculated, p.updated_at
            FROM assets a
            LEFT JOIN latest_prices p ON a.symbol = p.symbol
            """
        ).fetchall()

    results = []
    tokens = norm_q.split() if norm_q else []

    for r in rows:
        cats = json.loads(r["categories"])
        # 1) Önce kategori sınırı
        if cat != "all" and cat not in cats:
            continue

        # 2) Yalnızca bu kategori alt kümesinde arama
        if tokens:
            st = r["search_text"]
            if not all(tok in st for tok in tokens):
                continue

        spark = []
        if r["sparkline"]:
            try:
                spark = json.loads(r["sparkline"])
            except Exception:
                spark = []

        results.append({
            "symbol": r["symbol"],
            "name": r["name"],
            "categories": cats,
            "primary_category": r["primary_category"],
            "source": r["source"],
            "currency": r["currency"],
            "price": r["price"],
            "price_try": r["price_try"],
            "prev_close": r["prev_close"],
            "change_abs": r["change_abs"],
            "change_pct": r["change_pct"],
            "day_high": r["day_high"],
            "day_low": r["day_low"],
            "volume": r["volume"],
            "sparkline": [pt.get("value") for pt in spark if pt.get("value") is not None],
            "is_calculated": bool(r["is_calculated"]) if r["is_calculated"] is not None else False,
            "updated_at": r["updated_at"],
        })

    reverse = (sort_dir or "asc").lower() == "desc"

    def sort_key(item: dict):
        if sort_by == "price":
            v = item.get("price_try") if item.get("price_try") is not None else item.get("price")
            return (v is None, v if v is not None else 0.0)
        if sort_by == "change_pct":
            v = item.get("change_pct")
            return (v is None, v if v is not None else 0.0)
        if sort_by == "volume":
            v = item.get("volume")
            return (v is None, v if v is not None else 0.0)
        if sort_by == "name":
            return normalize_tr(item["name"])
        if sort_by == "symbol":
            return item["symbol"]
        # default: kategori sırası + sembol
        order = {"bist30": 1, "bist100": 2, "coin": 3, "altin": 4, "doviz": 5, "abd": 6, "endeks": 7}
        return (order.get(item["primary_category"], 99), item["symbol"])

    results.sort(key=sort_key, reverse=reverse)
    return results


def load_all_assets_raw() -> list[tuple[dict, str]]:
    """Tüm varlık + son fiyat satırlarını tek sorguda çeker (bellek içi önbellek için)."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                a.symbol, a.name, a.categories, a.primary_category,
                a.source, a.currency, a.search_text,
                p.price, p.price_try, p.prev_close, p.change_abs, p.change_pct,
                p.day_high, p.day_low, p.volume, p.sparkline,
                p.is_calculated, p.updated_at
            FROM assets a
            LEFT JOIN latest_prices p ON a.symbol = p.symbol
            """
        ).fetchall()

    out: list[tuple[dict, str]] = []
    for r in rows:
        cats = json.loads(r["categories"])
        spark = []
        if r["sparkline"]:
            try:
                spark = json.loads(r["sparkline"])
            except Exception:
                spark = []
        item = {
            "symbol": r["symbol"],
            "name": r["name"],
            "categories": cats,
            "primary_category": r["primary_category"],
            "source": r["source"],
            "currency": r["currency"],
            "price": r["price"],
            "price_try": r["price_try"],
            "prev_close": r["prev_close"],
            "change_abs": r["change_abs"],
            "change_pct": r["change_pct"],
            "day_high": r["day_high"],
            "day_low": r["day_low"],
            "volume": r["volume"],
            "sparkline": [pt.get("value") for pt in spark if pt.get("value") is not None],
            "is_calculated": bool(r["is_calculated"]) if r["is_calculated"] is not None else False,
            "updated_at": r["updated_at"],
        }
        out.append((item, r["search_text"] or ""))
    return out


def filter_assets_list(
    raw_items: list[tuple[dict, str]],
    category: str = "all",
    search: str = "",
    sort_by: str = "default",
    sort_dir: str = "asc",
) -> list[dict]:
    """Bellekteki varlık önbelleğini veritabanına gitmeden kategori/arama/sıralama ile süzer."""
    norm_q = normalize_tr(search)
    cat = (category or "all").strip().lower()
    tokens = norm_q.split() if norm_q else []

    results = []
    for item, st in raw_items:
        if cat != "all" and cat not in item["categories"]:
            continue
        if tokens and not all(tok in st for tok in tokens):
            continue
        results.append(item)

    reverse = (sort_dir or "asc").lower() == "desc"
    order = {"bist30": 1, "bist100": 2, "coin": 3, "altin": 4, "doviz": 5, "abd": 6, "endeks": 7}

    def sort_key(item: dict):
        if sort_by == "price":
            v = item.get("price_try") if item.get("price_try") is not None else item.get("price")
            return (v is None, v if v is not None else 0.0)
        if sort_by == "change_pct":
            v = item.get("change_pct")
            return (v is None, v if v is not None else 0.0)
        if sort_by == "volume":
            v = item.get("volume")
            return (v is None, v if v is not None else 0.0)
        if sort_by == "name":
            return normalize_tr(item["name"])
        if sort_by == "symbol":
            return item["symbol"]
        return (order.get(item["primary_category"], 99), item["symbol"])

    results.sort(key=sort_key, reverse=reverse)
    return results


def get_asset_history(symbol: str) -> dict | None:
    sym = symbol.strip().upper()
    with get_conn() as conn:
        asset = conn.execute(
            """
            SELECT a.symbol, a.name, a.categories, a.primary_category, a.source, a.currency,
                   p.price, p.price_try, p.prev_close, p.change_abs, p.change_pct,
                   p.day_high, p.day_low, p.volume, p.is_calculated, p.updated_at
            FROM assets a
            LEFT JOIN latest_prices p ON a.symbol = p.symbol
            WHERE UPPER(a.symbol) = ?
            """,
            (sym,),
        ).fetchone()

        if not asset:
            return None

        hist_rows = conn.execute(
            """
            SELECT trade_date, close_price, price_try, day_high, day_low, volume
            FROM price_history
            WHERE UPPER(symbol) = ?
            ORDER BY trade_date ASC
            LIMIT 120
            """,
            (sym,),
        ).fetchall()

    return {
        "asset": {
            "symbol": asset["symbol"],
            "name": asset["name"],
            "categories": json.loads(asset["categories"]),
            "primary_category": asset["primary_category"],
            "source": asset["source"],
            "currency": asset["currency"],
            "price": asset["price"],
            "price_try": asset["price_try"],
            "prev_close": asset["prev_close"],
            "change_abs": asset["change_abs"],
            "change_pct": asset["change_pct"],
            "day_high": asset["day_high"],
            "day_low": asset["day_low"],
            "volume": asset["volume"],
            "is_calculated": bool(asset["is_calculated"]) if asset["is_calculated"] is not None else False,
            "updated_at": asset["updated_at"],
        },
        "history": [
            {
                "date": h["trade_date"],
                "close": h["close_price"],
                "price_try": h["price_try"],
                "high": h["day_high"],
                "low": h["day_low"],
                "volume": h["volume"],
            }
            for h in hist_rows
        ],
    }


def run_queries(conn, queries: list[tuple[str, tuple]]) -> list:
    """Turso üzerinde birden fazla SELECT sorgusunu tek HTTP isteğinde, yerel SQLite'ta sırayla çalıştırır."""
    if hasattr(conn, "execute_batch"):
        return conn.execute_batch(queries)
    return [conn.execute(sql, params) for sql, params in queries]


def get_meta(filter_tabs: list[dict]) -> dict:
    with get_conn() as conn:
        c_assets, c_upd, c_runs = run_queries(conn, [
            ("SELECT categories FROM assets", ()),
            ("SELECT MAX(updated_at) as last_updated, COUNT(*) as priced_count FROM latest_prices", ()),
            (
                """
                SELECT started_at, finished_at, total_assets, succeeded, failed, status, notes
                FROM fetch_runs
                ORDER BY id DESC
                LIMIT 5
                """,
                (),
            ),
        ])
        rows = c_assets.fetchall()
        counts = {"all": len(rows)}
        for r in rows:
            for c in json.loads(r["categories"]):
                counts[c] = counts.get(c, 0) + 1
        last_update_row = c_upd.fetchone()
        runs = c_runs.fetchall()

    tabs_out = []
    for t in filter_tabs:
        tabs_out.append({
            **t,
            "count": counts.get(t["id"], 0),
        })

    return {
        "tabs": tabs_out,
        "last_updated": last_update_row["last_updated"] if last_update_row else None,
        "priced_count": last_update_row["priced_count"] if last_update_row else 0,
        "total_assets": counts["all"],
        "recent_runs": [dict(r) for r in runs],
    }


def count_active_alarms(owner: str) -> int:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM alarms WHERE owner = ? AND active = 1",
            ((owner or "").strip().lower(),),
        ).fetchone()
    return int(row["c"]) if row and row["c"] is not None else 0


def get_meta_bundle(filter_tabs: list[dict], owner: str | None = None) -> dict:
    """/api/meta için tüm özet verilerini tek Turso pipeline isteğinde toplar."""
    queries: list[tuple[str, tuple]] = [
        ("SELECT categories FROM assets", ()),
        ("SELECT MAX(updated_at) as last_updated, COUNT(*) as priced_count FROM latest_prices", ()),
        (
            """
            SELECT started_at, finished_at, total_assets, succeeded, failed, status, notes
            FROM fetch_runs
            ORDER BY id DESC
            LIMIT 5
            """,
            (),
        ),
        ("SELECT MAX(analysis_date) AS d FROM daily_analysis", ()),
        ("SELECT COUNT(*) AS c FROM funds", ()),
        ("SELECT status, COUNT(*) AS c, MAX(checked_at) AS last_at FROM cross_checks GROUP BY status", ()),
    ]
    if owner:
        queries.append(("SELECT COUNT(*) AS c FROM alarms WHERE owner = ? AND active = 1", (owner.strip().lower(),)))

    with get_conn() as conn:
        cursors = run_queries(conn, queries)
        rows = cursors[0].fetchall()
        last_update_row = cursors[1].fetchone()
        runs = cursors[2].fetchall()
        an_row = cursors[3].fetchone()
        fn_row = cursors[4].fetchone()
        cc_rows = cursors[5].fetchall()
        al_row = cursors[6].fetchone() if owner else None

    counts = {"all": len(rows)}
    for r in rows:
        for c in json.loads(r["categories"]):
            counts[c] = counts.get(c, 0) + 1

    tabs_out = [{**t, "count": counts.get(t["id"], 0)} for t in filter_tabs]

    cc_summary = {
        "total": 0,
        "verified": 0,
        "warning": 0,
        "divergent": 0,
        "unavailable": 0,
        "checked_at": None,
    }
    for r in cc_rows:
        st = r["status"]
        cnt = int(r["c"] or 0)
        cc_summary["total"] += cnt
        if st in cc_summary:
            cc_summary[st] += cnt
        lat = r["last_at"]
        if lat and (cc_summary["checked_at"] is None or lat > cc_summary["checked_at"]):
            cc_summary["checked_at"] = lat

    out = {
        "tabs": tabs_out,
        "last_updated": last_update_row["last_updated"] if last_update_row else None,
        "priced_count": last_update_row["priced_count"] if last_update_row else 0,
        "total_assets": counts["all"],
        "recent_runs": [dict(r) for r in runs],
        "analysis_date": an_row["d"] if an_row else None,
        "funds_count": int(fn_row["c"]) if fn_row and fn_row["c"] is not None else 0,
        "crosscheck_summary": cc_summary,
    }
    if owner:
        out["active_alarm_count"] = int(al_row["c"]) if al_row and al_row["c"] is not None else 0
    return out


def upsert_ohlc_rows(conn: sqlite3.Connection, symbol: str, candles: list[dict], currency: str) -> None:
    """Günlük OHLC mum verilerini price_history tablosuna kaydeder."""
    now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    rows = []
    for c in candles:
        d = c.get("date")
        cl = c.get("close")
        if not d or cl is None:
            continue
        rows.append((
            symbol,
            d,
            c.get("open"),
            float(cl),
            float(cl) if currency == "TRY" else None,
            c.get("high"),
            c.get("low"),
            c.get("volume"),
            now_iso,
        ))
    if not rows:
        return
    conn.executemany(
        """
        INSERT INTO price_history (
            symbol, trade_date, open_price, close_price, price_try, day_high, day_low, volume, recorded_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(symbol, trade_date) DO UPDATE SET
            open_price = COALESCE(excluded.open_price, price_history.open_price),
            close_price = excluded.close_price,
            price_try = COALESCE(excluded.price_try, price_history.price_try),
            day_high = COALESCE(excluded.day_high, price_history.day_high),
            day_low = COALESCE(excluded.day_low, price_history.day_low),
            volume = COALESCE(excluded.volume, price_history.volume),
            recorded_at = excluded.recorded_at
        """,
        rows,
    )


def get_ohlc_history(symbol: str, limit: int = 120) -> list[dict]:
    sym = symbol.strip().upper()
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT trade_date, open_price, close_price, day_high, day_low, volume
            FROM price_history
            WHERE UPPER(symbol) = ?
            ORDER BY trade_date ASC
            """,
            (sym,),
        ).fetchall()
    out = []
    for r in rows[-limit:]:
        cl = float(r["close_price"])
        op = float(r["open_price"]) if r["open_price"] is not None else cl
        hi = float(r["day_high"]) if r["day_high"] is not None else max(op, cl)
        lo = float(r["day_low"]) if r["day_low"] is not None else min(op, cl)
        out.append({
            "date": r["trade_date"],
            "open": op,
            "high": hi,
            "low": lo,
            "close": cl,
            "volume": float(r["volume"]) if r["volume"] is not None else 0.0,
        })
    return out


def upsert_analysis(conn: sqlite3.Connection, row: dict) -> None:
    conn.execute(
        """
        INSERT INTO daily_analysis (
            symbol, analysis_date, price, currency, score, signal, signal_key,
            rsi14, sma20, sma50, ema12, ema26, bb_lower, bb_upper, atr14,
            support_low, support_high, resistance_low, resistance_high,
            stop_ref, rr_ratio, summary_tr, created_at
        ) VALUES (
            :symbol, :analysis_date, :price, :currency, :score, :signal, :signal_key,
            :rsi14, :sma20, :sma50, :ema12, :ema26, :bb_lower, :bb_upper, :atr14,
            :support_low, :support_high, :resistance_low, :resistance_high,
            :stop_ref, :rr_ratio, :summary_tr, :created_at
        )
        ON CONFLICT(symbol, analysis_date) DO UPDATE SET
            price = excluded.price,
            currency = excluded.currency,
            score = excluded.score,
            signal = excluded.signal,
            signal_key = excluded.signal_key,
            rsi14 = excluded.rsi14,
            sma20 = excluded.sma20,
            sma50 = excluded.sma50,
            ema12 = excluded.ema12,
            ema26 = excluded.ema26,
            bb_lower = excluded.bb_lower,
            bb_upper = excluded.bb_upper,
            atr14 = excluded.atr14,
            support_low = excluded.support_low,
            support_high = excluded.support_high,
            resistance_low = excluded.resistance_low,
            resistance_high = excluded.resistance_high,
            stop_ref = excluded.stop_ref,
            rr_ratio = excluded.rr_ratio,
            summary_tr = excluded.summary_tr,
            created_at = excluded.created_at
        """,
        row,
    )


def get_latest_analysis_date() -> str | None:
    with get_conn() as conn:
        row = conn.execute("SELECT MAX(analysis_date) AS d FROM daily_analysis").fetchone()
    return row["d"] if row and row["d"] else None


def query_analysis(
    category: str = "all",
    search: str = "",
    signal_filter: str = "all",
    sort_by: str = "score",
    sort_dir: str = "desc",
) -> dict:
    """
    KATI KATEGORİ FİLTRELEME ile sabah teknik analiz sonuçlarını döndürür.
    """
    norm_q = normalize_tr(search)
    cat = (category or "all").strip().lower()
    sig_f = (signal_filter or "all").strip().lower()
    tokens = norm_q.split() if norm_q else []

    with get_conn() as conn:
        latest_row = conn.execute(
            "SELECT MAX(analysis_date) AS d, MAX(created_at) AS ts FROM daily_analysis"
        ).fetchone()
        analysis_date = latest_row["d"] if latest_row else None
        created_at = latest_row["ts"] if latest_row else None
        if not analysis_date:
            return {"analysis_date": None, "created_at": None, "count": 0, "summary": {}, "items": []}

        rows = conn.execute(
            """
            SELECT
                a.symbol, a.name, a.categories, a.primary_category, a.source, a.search_text,
                d.analysis_date, d.price, d.currency, d.score, d.signal, d.signal_key,
                d.rsi14, d.sma20, d.sma50, d.ema12, d.ema26,
                d.bb_lower, d.bb_upper, d.atr14,
                d.support_low, d.support_high, d.resistance_low, d.resistance_high,
                d.stop_ref, d.rr_ratio, d.summary_tr, d.created_at,
                p.price AS live_price, p.change_pct AS live_change_pct
            FROM daily_analysis d
            INNER JOIN assets a ON d.symbol = a.symbol
            LEFT JOIN latest_prices p ON d.symbol = p.symbol
            WHERE d.analysis_date = ?
            """,
            (analysis_date,),
        ).fetchall()

    results = []
    summary = {"total": 0, "buy_watch": 0, "positive": 0, "neutral": 0, "caution": 0}

    for r in rows:
        cats = json.loads(r["categories"])
        if cat != "all" and cat not in cats:
            continue
        if tokens and not all(tok in r["search_text"] for tok in tokens):
            continue

        sk = r["signal_key"]
        summary["total"] += 1
        if sk == "buy_watch":
            summary["buy_watch"] += 1
        elif sk == "positive":
            summary["positive"] += 1
        elif sk == "neutral":
            summary["neutral"] += 1
        else:
            summary["caution"] += 1

        if sig_f != "all" and sk != sig_f:
            continue

        results.append({
            "symbol": r["symbol"],
            "name": r["name"],
            "categories": cats,
            "primary_category": r["primary_category"],
            "source": r["source"],
            "analysis_date": r["analysis_date"],
            "price": r["live_price"] if r["live_price"] is not None else r["price"],
            "analysis_price": r["price"],
            "change_pct": r["live_change_pct"],
            "currency": r["currency"],
            "score": r["score"],
            "signal": r["signal"],
            "signal_key": r["signal_key"],
            "rsi14": r["rsi14"],
            "sma20": r["sma20"],
            "sma50": r["sma50"],
            "ema12": r["ema12"],
            "ema26": r["ema26"],
            "bb_lower": r["bb_lower"],
            "bb_upper": r["bb_upper"],
            "atr14": r["atr14"],
            "support_low": r["support_low"],
            "support_high": r["support_high"],
            "resistance_low": r["resistance_low"],
            "resistance_high": r["resistance_high"],
            "stop_ref": r["stop_ref"],
            "rr_ratio": r["rr_ratio"],
            "summary_tr": r["summary_tr"],
            "created_at": r["created_at"],
        })

    reverse = (sort_dir or "desc").lower() == "desc"

    def _k(item: dict):
        if sort_by == "symbol":
            return item["symbol"]
        if sort_by == "rsi14":
            v = item.get("rsi14")
            return (v is None, v if v is not None else 0.0)
        if sort_by == "rr_ratio":
            v = item.get("rr_ratio")
            return (v is None, v if v is not None else 0.0)
        if sort_by == "price":
            v = item.get("price")
            return (v is None, v if v is not None else 0.0)
        v = item.get("score")
        return (v is None, v if v is not None else 0.0)

    results.sort(key=_k, reverse=reverse)
    return {
        "analysis_date": analysis_date,
        "created_at": created_at,
        "count": len(results),
        "summary": summary,
        "items": results,
    }


def get_asset_analysis(symbol: str) -> dict | None:
    sym = symbol.strip().upper()
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT * FROM daily_analysis
            WHERE UPPER(symbol) = ?
            ORDER BY analysis_date DESC
            LIMIT 1
            """,
            (sym,),
        ).fetchone()
    return dict(row) if row else None


# ---------------- Ayarlar (AES-256-GCM Şifreli Telegram / Bildirim) ----------------

def get_settings(include_secrets: bool = True) -> dict:
    from security import decrypt_secret, encrypt_secret, mask_secret
    defaults = {
        "windows_toast": "1",
        "sound_enabled": "1",
        "telegram_enabled": "0",
        "telegram_token": "",
        "telegram_chat_id": "",
    }
    with get_conn() as conn:
        rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
    for r in rows:
        defaults[r["key"]] = r["value"]

    raw_tok = defaults["telegram_token"]
    raw_cid = defaults["telegram_chat_id"]
    dec_tok = decrypt_secret(raw_tok)
    dec_cid = decrypt_secret(raw_cid)

    # Eski düz metin kayıt varsa sessizce AES-256-GCM ile şifreleyip güncelle
    with get_conn() as conn:
        if raw_tok and not raw_tok.startswith("enc:v1:"):
            conn.execute("UPDATE app_settings SET value = ? WHERE key = 'telegram_token'", (encrypt_secret(raw_tok),))
        if raw_cid and not raw_cid.startswith("enc:v1:"):
            conn.execute("UPDATE app_settings SET value = ? WHERE key = 'telegram_chat_id'", (encrypt_secret(raw_cid),))

    out = {
        "windows_toast": defaults["windows_toast"] == "1",
        "sound_enabled": defaults["sound_enabled"] == "1",
        "telegram_enabled": defaults["telegram_enabled"] == "1",
        "telegram_token_set": bool(dec_tok),
        "telegram_token_masked": mask_secret(dec_tok),
        "telegram_chat_id_masked": mask_secret(dec_cid),
    }
    if include_secrets:
        out["telegram_token"] = dec_tok
        out["telegram_chat_id"] = dec_cid
    return out


def save_settings(payload: dict) -> dict:
    from security import encrypt_secret
    with get_conn() as conn:
        for k in ("windows_toast", "sound_enabled", "telegram_enabled"):
            if k in payload:
                conn.execute(
                    """
                    INSERT INTO app_settings (key, value) VALUES (?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value
                    """,
                    (k, "1" if payload[k] else "0"),
                )
        # Boş gönderilirse mevcut şifreli anahtarı koru (silmek için clear_telegram_secrets=true)
        if payload.get("clear_telegram_secrets"):
            conn.execute("DELETE FROM app_settings WHERE key IN ('telegram_token', 'telegram_chat_id')")
        else:
            for k in ("telegram_token", "telegram_chat_id"):
                if k in payload:
                    val = str(payload[k] or "").strip()
                    if val:
                        conn.execute(
                            """
                            INSERT INTO app_settings (key, value) VALUES (?, ?)
                            ON CONFLICT(key) DO UPDATE SET value = excluded.value
                            """,
                            (k, encrypt_secret(val)),
                        )
    return get_settings(include_secrets=False)


# ---------------- Kullanıcı & Oturum Yönetimi ----------------

def has_auth_user() -> bool:
    with get_conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM auth_users").fetchone()
    return bool(row and row["cnt"] > 0)


def create_or_update_auth_user(username: str, password_hash: str, role: str = "admin") -> None:
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    uname = (username or "admin").strip().lower()
    r = "admin" if role == "admin" else "user"
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO auth_users (username, password_hash, role, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(username) DO UPDATE SET
                password_hash = excluded.password_hash,
                updated_at = excluded.updated_at
            """,
            (uname, password_hash, r, now_iso, now_iso),
        )


def _parse_device_label(ua: str) -> str:
    s = (ua or "").lower()
    if not s:
        return "Bilinmeyen cihaz"
    if "iphone" in s or "ipad" in s:
        os_name = "iPhone/iPad"
    elif "android" in s:
        os_name = "Android"
    elif "windows" in s:
        os_name = "Windows"
    elif "macintosh" in s or "mac os" in s:
        os_name = "Mac"
    elif "linux" in s:
        os_name = "Linux"
    else:
        os_name = "Cihaz"
    if "edg/" in s:
        br = "Edge"
    elif "chrome/" in s and "edg/" not in s:
        br = "Chrome"
    elif "safari/" in s and "chrome/" not in s:
        br = "Safari"
    elif "firefox/" in s:
        br = "Firefox"
    else:
        br = ""
    return f"{os_name} ({br})" if br else os_name


def _parse_iso_dt(val: str | None) -> datetime | None:
    if not val:
        return None
    try:
        dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def list_auth_users() -> list[dict]:
    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.isoformat(timespec="seconds")
    online_window_sec = 300  # son 5 dk içinde istek yaptıysa "Aktif"
    with get_conn() as conn:
        user_rows = conn.execute(
            "SELECT username, role, totp_enabled, created_at, updated_at FROM auth_users ORDER BY role ASC, username ASC"
        ).fetchall()
        sess_rows = conn.execute(
            "SELECT username, ip, user_agent, created_at, last_seen_at, expires_at FROM auth_sessions WHERE expires_at > ?",
            (now_iso,),
        ).fetchall()
        log_rows = conn.execute(
            """
            SELECT username, MAX(created_at) AS last_login_at
            FROM auth_audit_log
            WHERE event = 'login' AND status = 'ok'
            GROUP BY username
            """
        ).fetchall()

    sess_by_user: dict[str, list[dict]] = {}
    for s in sess_rows:
        u = str(s["username"] or "").strip().lower()
        sess_by_user.setdefault(u, []).append(dict(s))
    last_login_map = {str(r["username"] or "").strip().lower(): r["last_login_at"] for r in log_rows}

    out = []
    for r in user_rows:
        item = dict(r)
        uname = str(item["username"] or "").strip().lower()
        active = sess_by_user.get(uname, [])
        best_seen_dt = None
        best_seen_iso = None
        best_ua = ""
        for s in active:
            cand_iso = s.get("last_seen_at") or s.get("created_at")
            cand_dt = _parse_iso_dt(cand_iso)
            if cand_dt and (best_seen_dt is None or cand_dt > best_seen_dt):
                best_seen_dt = cand_dt
                best_seen_iso = cand_dt.astimezone(timezone.utc).isoformat(timespec="seconds")
                best_ua = s.get("user_agent") or ""
        last_login_iso = last_login_map.get(uname)
        if not best_seen_iso and last_login_iso:
            best_seen_iso = last_login_iso
            best_seen_dt = _parse_iso_dt(last_login_iso)

        is_online = False
        if active and best_seen_dt:
            is_online = (now_dt - best_seen_dt).total_seconds() <= online_window_sec

        item["is_online"] = is_online
        item["has_active_session"] = len(active) > 0
        item["active_sessions"] = len(active)
        item["last_seen_at"] = best_seen_iso
        item["last_login_at"] = last_login_iso
        item["last_device"] = _parse_device_label(best_ua) if active else ""
        out.append(item)
    return out


def delete_auth_user(username: str) -> bool:
    uname = (username or "").strip().lower()
    with get_conn() as conn:
        row = conn.execute("SELECT role FROM auth_users WHERE username = ?", (uname,)).fetchone()
        if not row or row["role"] == "admin":
            return False
        conn.execute("DELETE FROM auth_sessions WHERE username = ?", (uname,))
        conn.execute("DELETE FROM portfolio_positions WHERE owner = ?", (uname,))
        conn.execute("DELETE FROM alarms WHERE owner = ?", (uname,))
        cur = conn.execute("DELETE FROM auth_users WHERE username = ?", (uname,))
    return cur.rowcount > 0


def get_auth_user(username: str) -> dict | None:
    uname = (username or "").strip().lower()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM auth_users WHERE username = ?", (uname,)).fetchone()
    return dict(row) if row else None


def save_session(token_hash: str, username: str, ip: str, user_agent: str, expires_at: str) -> None:
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with get_conn() as conn:
        # Süresi dolmuş oturumları temizle
        conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (now_iso,))
        conn.execute(
            """
            INSERT INTO auth_sessions (token_hash, username, ip, user_agent, created_at, last_seen_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (token_hash, username, ip[:64], (user_agent or "")[:180], now_iso, now_iso, expires_at),
        )


def touch_session(token_hash: str) -> None:
    if not token_hash:
        return
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with get_conn() as conn:
        conn.execute(
            "UPDATE auth_sessions SET last_seen_at = ? WHERE token_hash = ?",
            (now_iso, token_hash),
        )


def get_valid_session(token_hash: str) -> dict | None:
    if not token_hash:
        return None
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with get_conn() as conn:
        row = conn.execute(
            "SELECT username, ip, expires_at FROM auth_sessions WHERE token_hash = ? AND expires_at > ?",
            (token_hash, now_iso),
        ).fetchone()
    return dict(row) if row else None


def delete_session(token_hash: str) -> None:
    if not token_hash:
        return
    with get_conn() as conn:
        conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_hash,))


def revoke_all_sessions() -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM auth_sessions")


def set_user_totp(username: str, secret_enc: str | None, enabled: bool) -> None:
    uname = (username or "").strip().lower()
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with get_conn() as conn:
        conn.execute(
            "UPDATE auth_users SET totp_secret_enc = ?, totp_enabled = ?, updated_at = ? WHERE username = ?",
            (secret_enc, 1 if enabled else 0, now_iso, uname),
        )


def log_auth_event(username: str, ip: str, event: str, status: str, detail: str = "") -> None:
    now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO auth_audit_log (username, ip, event, status, detail, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ((username or "")[:40], (ip or "")[:64], event[:40], status[:20], (detail or "")[:160], now_iso),
        )
        # Son 100 güvenlik kaydını tut
        conn.execute(
            "DELETE FROM auth_audit_log WHERE id NOT IN (SELECT id FROM auth_audit_log ORDER BY id DESC LIMIT 100)"
        )


def get_auth_audit_logs(limit: int = 18) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT username, ip, event, status, detail, created_at FROM auth_audit_log ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------- Alarmlar ----------------

def list_alarms(owner: str | None = None) -> list[dict]:
    with get_conn() as conn:
        if owner:
            rows = conn.execute(
                """
                SELECT al.*, a.name AS asset_name, a.currency AS asset_currency,
                       a.primary_category, p.price AS current_price, p.change_pct
                FROM alarms al
                LEFT JOIN assets a ON UPPER(al.symbol) = UPPER(a.symbol)
                LEFT JOIN latest_prices p ON UPPER(al.symbol) = UPPER(p.symbol)
                WHERE al.owner = ?
                ORDER BY al.active DESC, al.id DESC
                """,
                (owner.strip().lower(),),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT al.*, a.name AS asset_name, a.currency AS asset_currency,
                       a.primary_category, p.price AS current_price, p.change_pct
                FROM alarms al
                LEFT JOIN assets a ON UPPER(al.symbol) = UPPER(a.symbol)
                LEFT JOIN latest_prices p ON UPPER(al.symbol) = UPPER(p.symbol)
                ORDER BY al.active DESC, al.id DESC
                """
            ).fetchall()
    return [dict(r) for r in rows]


def create_alarm(symbol: str, condition: str, target_value: float, note: str = "", owner: str = "admin") -> dict:
    now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    sym = symbol.strip().upper()
    own = (owner or "admin").strip().lower()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO alarms (symbol, condition, target_value, note, active, owner, created_at)
            VALUES (?, ?, ?, ?, 1, ?, ?)
            """,
            (sym, condition, float(target_value), note.strip(), own, now_iso),
        )
        aid = cur.lastrowid
        row = conn.execute("SELECT * FROM alarms WHERE id = ?", (aid,)).fetchone()
    return dict(row)


def delete_alarm(alarm_id: int, owner: str | None = None) -> bool:
    with get_conn() as conn:
        if owner:
            cur = conn.execute("DELETE FROM alarms WHERE id = ? AND owner = ?", (int(alarm_id), owner.strip().lower()))
        else:
            cur = conn.execute("DELETE FROM alarms WHERE id = ?", (int(alarm_id),))
    return cur.rowcount > 0


def reset_alarm(alarm_id: int, owner: str | None = None) -> bool:
    with get_conn() as conn:
        if owner:
            cur = conn.execute(
                "UPDATE alarms SET active = 1, triggered_at = NULL, triggered_price = NULL WHERE id = ? AND owner = ?",
                (int(alarm_id), owner.strip().lower()),
            )
        else:
            cur = conn.execute(
                "UPDATE alarms SET active = 1, triggered_at = NULL, triggered_price = NULL WHERE id = ?",
                (int(alarm_id),),
            )
    return cur.rowcount > 0


def mark_alarm_triggered(alarm_id: int, price: float, ts_iso: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE alarms SET active = 0, triggered_at = ?, triggered_price = ? WHERE id = ?",
            (ts_iso, float(price), int(alarm_id)),
        )


# ---------------- Portföy & Kâr/Zarar ----------------

def list_portfolio_summary(owner: str | None = None) -> dict:
    usd_try = get_latest_price_value("USD/TRY") or 1.0
    with get_conn() as conn:
        if owner:
            rows = conn.execute(
                """
                SELECT pos.*, a.name AS asset_name, a.primary_category,
                       p.price AS live_price, p.price_try AS live_price_try,
                       p.prev_close, p.change_pct, p.currency AS asset_currency
                FROM portfolio_positions pos
                LEFT JOIN assets a ON UPPER(pos.symbol) = UPPER(a.symbol)
                LEFT JOIN latest_prices p ON UPPER(pos.symbol) = UPPER(p.symbol)
                WHERE pos.owner = ?
                ORDER BY pos.id DESC
                """,
                (owner.strip().lower(),),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT pos.*, a.name AS asset_name, a.primary_category,
                       p.price AS live_price, p.price_try AS live_price_try,
                       p.prev_close, p.change_pct, p.currency AS asset_currency
                FROM portfolio_positions pos
                LEFT JOIN assets a ON UPPER(pos.symbol) = UPPER(a.symbol)
                LEFT JOIN latest_prices p ON UPPER(pos.symbol) = UPPER(p.symbol)
                ORDER BY pos.id DESC
                """
            ).fetchall()

    positions = []
    total_value_try = 0.0
    total_cost_try = 0.0
    daily_pnl_try = 0.0

    for r in rows:
        qty = float(r["quantity"])
        avg_cost = float(r["avg_cost"])
        curr = r["asset_currency"] or r["currency"] or "TRY"
        fx = usd_try if curr == "USD" else 1.0

        live_p = float(r["live_price"]) if r["live_price"] is not None else avg_cost
        live_try = float(r["live_price_try"]) if r["live_price_try"] is not None else (live_p * fx)
        cost_try = avg_cost * fx * qty
        val_try = live_try * qty
        pnl_try = val_try - cost_try
        pnl_pct = ((val_try / cost_try) - 1.0) * 100.0 if cost_try > 0 else 0.0

        prev_c = float(r["prev_close"]) if r["prev_close"] is not None else live_p
        day_diff_try = (live_p - prev_c) * fx * qty

        total_value_try += val_try
        total_cost_try += cost_try
        daily_pnl_try += day_diff_try

        positions.append({
            "id": r["id"],
            "symbol": r["symbol"],
            "asset_name": r["asset_name"] or r["symbol"],
            "primary_category": r["primary_category"] or "other",
            "quantity": qty,
            "avg_cost": avg_cost,
            "currency": curr,
            "live_price": live_p,
            "live_value_try": val_try,
            "cost_total_try": cost_try,
            "pnl_try": pnl_try,
            "pnl_pct": pnl_pct,
            "daily_pnl_try": day_diff_try,
            "change_pct": r["change_pct"],
            "note": r["note"],
            "updated_at": r["updated_at"],
        })

    for pos in positions:
        pos["weight_pct"] = (pos["live_value_try"] / total_value_try * 100.0) if total_value_try > 0 else 0.0

    positions.sort(key=lambda x: x["live_value_try"], reverse=True)
    total_pnl_try = total_value_try - total_cost_try
    total_pnl_pct = ((total_value_try / total_cost_try) - 1.0) * 100.0 if total_cost_try > 0 else 0.0

    best = max(positions, key=lambda x: x["pnl_pct"]) if positions else None
    worst = min(positions, key=lambda x: x["pnl_pct"]) if positions else None

    return {
        "total_value_try": total_value_try,
        "total_cost_try": total_cost_try,
        "total_pnl_try": total_pnl_try,
        "total_pnl_pct": total_pnl_pct,
        "daily_pnl_try": daily_pnl_try,
        "usd_try": usd_try,
        "position_count": len(positions),
        "best": {"symbol": best["symbol"], "pnl_pct": best["pnl_pct"]} if best else None,
        "worst": {"symbol": worst["symbol"], "pnl_pct": worst["pnl_pct"]} if worst else None,
        "positions": positions,
    }


def add_or_update_position(symbol: str, quantity: float, avg_cost: float, note: str = "", owner: str = "admin") -> dict:
    now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    sym = symbol.strip().upper()
    own = (owner or "admin").strip().lower()
    with get_conn() as conn:
        asset = conn.execute("SELECT currency FROM assets WHERE UPPER(symbol) = ?", (sym,)).fetchone()
        curr = asset["currency"] if asset else "TRY"
        cur = conn.execute(
            """
            INSERT INTO portfolio_positions (symbol, quantity, avg_cost, currency, note, owner, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (sym, float(quantity), float(avg_cost), curr, note.strip(), own, now_iso, now_iso),
        )
        pid = cur.lastrowid
        row = conn.execute("SELECT * FROM portfolio_positions WHERE id = ?", (pid,)).fetchone()
    return dict(row)


def delete_position(pos_id: int, owner: str | None = None) -> bool:
    with get_conn() as conn:
        if owner:
            cur = conn.execute("DELETE FROM portfolio_positions WHERE id = ? AND owner = ?", (int(pos_id), owner.strip().lower()))
        else:
            cur = conn.execute("DELETE FROM portfolio_positions WHERE id = ?", (int(pos_id),))
    return cur.rowcount > 0


# ---------------- Sabah Analizi Başarı Karnesi (Backtest) ----------------

def compute_analysis_backtest() -> dict:
    """Geçmiş günlerdeki sabah analizi sinyallerini güncel/sonraki fiyatlarla karşılaştırır."""
    with get_conn() as conn:
        dates = [
            r["analysis_date"]
            for r in conn.execute("SELECT DISTINCT analysis_date FROM daily_analysis ORDER BY analysis_date ASC").fetchall()
        ]
        if not dates:
            return {"days_tracked": 0, "evaluated": 0, "hit_rate": None, "avg_return_pct": None, "support_hits": 0, "resistance_hits": 0, "message": "Henüz analiz kaydı yok."}

        rows = conn.execute(
            """
            SELECT d.symbol, d.analysis_date, d.price AS entry_price, d.signal_key,
                   d.support_low, d.support_high, d.resistance_low, d.resistance_high,
                   p.price AS live_price, p.day_high, p.day_low
            FROM daily_analysis d
            LEFT JOIN latest_prices p ON d.symbol = p.symbol
            WHERE p.price IS NOT NULL AND d.price IS NOT NULL AND d.price > 0
            """
        ).fetchall()

    evaluated = 0
    hits = 0
    returns = []
    support_hits = 0
    resistance_hits = 0
    latest_date = dates[-1]
    only_same_day = len(dates) == 1

    for r in rows:
        entry = float(r["entry_price"])
        live = float(r["live_price"])
        hi = float(r["day_high"]) if r["day_high"] is not None else live
        lo = float(r["day_low"]) if r["day_low"] is not None else live
        pct = ((live / entry) - 1.0) * 100.0

        sk = r["signal_key"]
        if sk in ("buy_watch", "positive", "caution"):
            evaluated += 1
            if sk in ("buy_watch", "positive"):
                returns.append(pct)
                if pct >= 0:
                    hits += 1
            elif sk == "caution":
                if pct <= 0:
                    hits += 1

        if r["support_high"] is not None and lo <= float(r["support_high"]):
            support_hits += 1
        if r["resistance_low"] is not None and hi >= float(r["resistance_low"]):
            resistance_hits += 1

    avg_ret = (sum(returns) / len(returns)) if returns else None
    hit_rate = (hits / evaluated * 100.0) if evaluated > 0 else None

    return {
        "days_tracked": len(dates),
        "first_date": dates[0],
        "latest_date": latest_date,
        "evaluated": evaluated,
        "hit_rate": round(hit_rate, 1) if hit_rate is not None else None,
        "avg_return_pct": round(avg_ret, 2) if avg_ret is not None else None,
        "support_hits": support_hits,
        "resistance_hits": resistance_hits,
        "note": (
            "Bugün ilk analiz günü — sonraki günler eklendikçe karne otomatik kesinleşir."
            if only_same_day
            else f"{len(dates)} günlük arşiv üzerinden hesaplandı."
        ),
    }


# ---------------- Çapraz Veri Doğrulama ----------------

def upsert_cross_checks(items: list[dict]) -> None:
    if not items:
        return
    with get_conn() as conn:
        conn.executemany(
            """
            INSERT INTO cross_checks (
                symbol, name, category, currency,
                source_a, price_a, source_b, price_b,
                diff_pct, status, checked_at
            ) VALUES (
                :symbol, :name, :category, :currency,
                :source_a, :price_a, :source_b, :price_b,
                :diff_pct, :status, :checked_at
            )
            ON CONFLICT(symbol) DO UPDATE SET
                name = excluded.name,
                category = excluded.category,
                currency = excluded.currency,
                source_a = excluded.source_a,
                price_a = excluded.price_a,
                source_b = excluded.source_b,
                price_b = excluded.price_b,
                diff_pct = excluded.diff_pct,
                status = excluded.status,
                checked_at = excluded.checked_at
            """,
            items,
        )


def get_cross_checks_summary() -> dict:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM cross_checks
            ORDER BY
                CASE status
                    WHEN 'divergent' THEN 1
                    WHEN 'warning' THEN 2
                    WHEN 'verified' THEN 3
                    ELSE 4
                END,
                symbol ASC
            """
        ).fetchall()
    items = [dict(r) for r in rows]
    summary = {
        "total": len(items),
        "verified": sum(1 for x in items if x["status"] == "verified"),
        "warning": sum(1 for x in items if x["status"] == "warning"),
        "divergent": sum(1 for x in items if x["status"] == "divergent"),
        "unavailable": sum(1 for x in items if x["status"] == "unavailable"),
        "checked_at": max((x["checked_at"] for x in items), default=None),
    }
    return {"summary": summary, "items": items}


# ---------------- Çoklu Vade Coin İndikatör Tarayıcısı (1H Kısa / 1D Orta) ----------------

def save_coin_scan(items: list[dict]) -> None:
    if not items:
        return
    with get_conn() as conn:
        conn.executemany(
            """
            INSERT INTO coin_signals (
                symbol, timeframe, name, scan_at, price, action, verdict, score,
                rsi14, supertrend_dir, ema20, macd_hist, vwap, atr14,
                target_price, stop_price, reasons, tags_json
            ) VALUES (
                :symbol, :timeframe, :name, :scan_at, :price, :action, :verdict, :score,
                :rsi14, :supertrend_dir, :ema20, :macd_hist, :vwap, :atr14,
                :target_price, :stop_price, :reasons, :tags_json
            )
            ON CONFLICT(symbol, timeframe) DO UPDATE SET
                name = excluded.name,
                scan_at = excluded.scan_at,
                price = excluded.price,
                action = excluded.action,
                verdict = excluded.verdict,
                score = excluded.score,
                rsi14 = excluded.rsi14,
                supertrend_dir = excluded.supertrend_dir,
                ema20 = excluded.ema20,
                macd_hist = excluded.macd_hist,
                vwap = excluded.vwap,
                atr14 = excluded.atr14,
                target_price = excluded.target_price,
                stop_price = excluded.stop_price,
                reasons = excluded.reasons,
                tags_json = excluded.tags_json
            """,
            items,
        )


def get_latest_coin_scan(action_filter: str = "all", timeframe: str = "1h") -> dict:
    af = (action_filter or "all").lower()
    tf = (timeframe or "1h").lower()
    if tf not in ("1h", "1d", "4h"):
        tf = "1h"
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT cs.*, p.price AS live_price, p.change_pct AS live_change_pct
            FROM coin_signals cs
            LEFT JOIN latest_prices p ON cs.symbol = p.symbol
            WHERE cs.timeframe = ?
            ORDER BY cs.score DESC
            """,
            (tf,),
        ).fetchall()

    all_items = []
    summary = {"total": 0, "buy": 0, "sell": 0, "wait": 0, "scan_at": None, "timeframe": tf}
    for r in rows:
        d = dict(r)
        if d.get("live_price") is not None:
            d["price"] = d["live_price"]
        try:
            d["tags"] = json.loads(d.get("tags_json") or "[]")
        except Exception:
            d["tags"] = []
        d.pop("tags_json", None)

        summary["total"] += 1
        summary["scan_at"] = d["scan_at"] if not summary["scan_at"] else max(summary["scan_at"], d["scan_at"])
        if d["action"] == "buy":
            summary["buy"] += 1
        elif d["action"] == "sell":
            summary["sell"] += 1
        else:
            summary["wait"] += 1
        all_items.append(d)

    filtered = all_items if af == "all" else [x for x in all_items if x["action"] == af]
    if af == "sell":
        filtered.sort(key=lambda x: x["score"])
    return {"summary": summary, "items": filtered}


# ---------------- Türk Yatırım Fonları (TEFAS / Fintables) ----------------

def _hydrate_fund_row(row: sqlite3.Row) -> dict:
    d = dict(row)
    try:
        d["returns"] = json.loads(d.pop("returns_json", "{}") or "{}")
    except Exception:
        d["returns"] = {}
    try:
        d["allocations"] = json.loads(d.pop("allocations_json", "[]") or "[]")
    except Exception:
        d["allocations"] = []
    try:
        d["holdings"] = json.loads(d.pop("holdings_json", "[]") or "[]")
    except Exception:
        d["holdings"] = []
    return d


def upsert_fund(fund: dict) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO funds (
                code, name, founder, category, price, total_value, investor_count,
                market_share, management_fee, tax_info, buy_valor, sell_valor,
                risk_level, returns_json, allocations_json, holdings_json,
                portfolio_date, asset_date, holdings_date, tefas, updated_at
            ) VALUES (
                :code, :name, :founder, :category, :price, :total_value, :investor_count,
                :market_share, :management_fee, :tax_info, :buy_valor, :sell_valor,
                :risk_level, :returns_json, :allocations_json, :holdings_json,
                :portfolio_date, :asset_date, :holdings_date, :tefas, :updated_at
            )
            ON CONFLICT(code) DO UPDATE SET
                name = excluded.name,
                founder = excluded.founder,
                category = excluded.category,
                price = excluded.price,
                total_value = excluded.total_value,
                investor_count = excluded.investor_count,
                market_share = excluded.market_share,
                management_fee = excluded.management_fee,
                tax_info = excluded.tax_info,
                buy_valor = excluded.buy_valor,
                sell_valor = excluded.sell_valor,
                risk_level = excluded.risk_level,
                returns_json = excluded.returns_json,
                allocations_json = excluded.allocations_json,
                holdings_json = excluded.holdings_json,
                portfolio_date = excluded.portfolio_date,
                asset_date = excluded.asset_date,
                holdings_date = excluded.holdings_date,
                tefas = excluded.tefas,
                updated_at = excluded.updated_at
            """,
            fund,
        )


def upsert_funds_bulk_meta(rows: list[dict]) -> None:
    """Tüm TEFAS listesini ekler/günceller; mevcut zengin detay alanlarını korur."""
    if not rows:
        return
    with get_conn() as conn:
        conn.executemany(
            """
            INSERT INTO funds (
                code, name, category, returns_json, tefas, updated_at
            ) VALUES (
                :code, :name, :category, :returns_json, :tefas, :updated_at
            )
            ON CONFLICT(code) DO UPDATE SET
                name = excluded.name,
                category = excluded.category,
                returns_json = excluded.returns_json,
                tefas = excluded.tefas,
                updated_at = excluded.updated_at
            """,
            rows,
        )


def count_funds() -> int:
    with get_conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM funds").fetchone()
    return int(row["cnt"]) if row else 0


def get_fund(code: str) -> dict | None:
    clean = (code or "").upper().strip()
    if not clean:
        return None
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM funds WHERE code = ?", (clean,)).fetchone()
    return _hydrate_fund_row(row) if row else None


def list_funds(category: str = "all", search: str = "", sort_by: str = "investor_count", sort_dir: str = "desc") -> list[dict]:
    cat = (category or "all").lower().strip()
    q_norm = normalize_tr(search)
    with get_conn() as conn:
        if cat and cat != "all":
            rows = conn.execute("SELECT * FROM funds WHERE category = ?", (cat,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM funds").fetchall()

    items = [_hydrate_fund_row(r) for r in rows]
    if q_norm:
        items = [
            x for x in items
            if q_norm in normalize_tr(x["code"])
            or q_norm in normalize_tr(x["name"])
            or q_norm in normalize_tr(x.get("founder", ""))
        ]

    reverse = (sort_dir or "desc").lower() != "asc"

    if sort_by == "code":
        items.sort(key=lambda x: x.get("code") or "", reverse=reverse)
    elif sort_by == "price":
        items.sort(key=lambda x: (1 if x.get("price") is not None else 0, float(x.get("price") or 0)), reverse=reverse)
    elif sort_by == "total_value":
        items.sort(key=lambda x: (1 if x.get("total_value") is not None else 0, float(x.get("total_value") or 0)), reverse=reverse)
    elif sort_by == "ret_1m":
        items.sort(key=lambda x: (1 if (x.get("returns") or {}).get("1m") is not None else 0, float((x.get("returns") or {}).get("1m") or 0)), reverse=reverse)
    elif sort_by == "ret_1y":
        items.sort(key=lambda x: (1 if (x.get("returns") or {}).get("1y") is not None else 0, float((x.get("returns") or {}).get("1y") or 0)), reverse=reverse)
    elif sort_by == "risk":
        items.sort(key=lambda x: (1 if x.get("risk_level") is not None else 0, int(x.get("risk_level") or 0)), reverse=reverse)
    else:
        # Popüler / detayı hazır fonlar üstte, ardından 1Y getiriye göre
        items.sort(
            key=lambda x: (
                int(x.get("investor_count") or 0),
                1 if x.get("price") is not None else 0,
                float((x.get("returns") or {}).get("1y") if (x.get("returns") or {}).get("1y") is not None else -999999),
            ),
            reverse=reverse,
        )
    return items


# ---------------- Günlük Otomatik Sistem Denetimi & Raporlar (7/24 Bulut) ----------------

def set_app_kv(key: str, value: str) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO app_settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (str(key), str(value)),
        )


def get_app_kv(key: str, default: str = "") -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (str(key),)).fetchone()
    return str(row["value"]) if row else default


def has_daily_health_report(report_date: str) -> bool:
    with get_conn() as conn:
        row = conn.execute("SELECT 1 FROM daily_health_reports WHERE report_date = ?", (report_date,)).fetchone()
    return row is not None


def save_daily_health_report(report: dict) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO daily_health_reports (
                report_date, checked_at, overall, total_assets, ok_assets, bad_prices,
                cc_verified, cc_warnings, cc_divergent, funds_count,
                cleaned_sessions, cleaned_logs, summary_tr, details_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(report_date) DO UPDATE SET
                checked_at = excluded.checked_at,
                overall = excluded.overall,
                total_assets = excluded.total_assets,
                ok_assets = excluded.ok_assets,
                bad_prices = excluded.bad_prices,
                cc_verified = excluded.cc_verified,
                cc_warnings = excluded.cc_warnings,
                cc_divergent = excluded.cc_divergent,
                funds_count = excluded.funds_count,
                cleaned_sessions = excluded.cleaned_sessions,
                cleaned_logs = excluded.cleaned_logs,
                summary_tr = excluded.summary_tr,
                details_json = excluded.details_json
            """,
            (
                report["report_date"],
                report["checked_at"],
                report["overall"],
                int(report.get("total_assets", 0)),
                int(report.get("ok_assets", 0)),
                int(report.get("bad_prices", 0)),
                int(report.get("cc_verified", 0)),
                int(report.get("cc_warnings", 0)),
                int(report.get("cc_divergent", 0)),
                int(report.get("funds_count", 0)),
                int(report.get("cleaned_sessions", 0)),
                int(report.get("cleaned_logs", 0)),
                report["summary_tr"],
                json.dumps(report.get("details", {}), ensure_ascii=False),
            ),
        )


def list_daily_health_reports(limit: int = 30) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM daily_health_reports ORDER BY report_date DESC LIMIT ?",
            (max(1, min(100, int(limit))),),
        ).fetchall()
    out = []
    for r in rows:
        try:
            details = json.loads(r["details_json"] or "{}")
        except Exception:
            details = {}
        out.append({
            "report_date": r["report_date"],
            "checked_at": r["checked_at"],
            "overall": r["overall"],
            "total_assets": r["total_assets"],
            "ok_assets": r["ok_assets"],
            "bad_prices": r["bad_prices"],
            "cc_verified": r["cc_verified"],
            "cc_warnings": r["cc_warnings"],
            "cc_divergent": r["cc_divergent"],
            "funds_count": r["funds_count"],
            "cleaned_sessions": r["cleaned_sessions"],
            "cleaned_logs": r["cleaned_logs"],
            "summary_tr": r["summary_tr"],
            "details": details,
        })
    return out


def record_coin_opportunity_alert(
    symbol: str,
    name: str,
    timeframe: str,
    price: float,
    target_price: float | None,
    stop_price: float | None,
    score: float,
    rsi14: float | None,
    reasons: str,
    kind: str = "opportunity",
    currency: str = "USD",
    category: str = "coin",
) -> int:
    now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    curr = str(currency or "USD").upper()[:8]
    cat = str(category or "coin").lower()[:24]
    if cat.startswith("yb_"):
        cat = "yabanci"
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO coin_opportunity_alerts
                (symbol, name, timeframe, price, target_price, stop_price, score, rsi14, reasons, kind, currency, category, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(symbol or "").upper(),
                name or symbol,
                str(timeframe or "1h"),
                float(price or 0.0),
                float(target_price) if target_price is not None else None,
                float(stop_price) if stop_price is not None else None,
                float(score or 0.0),
                float(rsi14) if rsi14 is not None else None,
                str(reasons or "")[:300],
                str(kind or "opportunity"),
                curr,
                cat,
                now_iso,
            ),
        )
        # Son 120 kaydı tut, veritabanını şişirme
        conn.execute(
            """
            DELETE FROM coin_opportunity_alerts
            WHERE id NOT IN (SELECT id FROM coin_opportunity_alerts ORDER BY id DESC LIMIT 120)
            """
        )
        return int(cur.lastrowid or 0)


def get_recent_coin_opportunities(limit: int = 25, category: str = "all") -> list[dict]:
    lim = max(1, min(100, int(limit)))
    cat = str(category or "all").lower().strip()
    with get_conn() as conn:
        if cat and cat != "all":
            rows = conn.execute(
                "SELECT * FROM coin_opportunity_alerts WHERE LOWER(COALESCE(category, 'coin')) = ? ORDER BY id DESC LIMIT ?",
                (cat, lim),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM coin_opportunity_alerts ORDER BY id DESC LIMIT ?",
                (lim,),
            ).fetchall()
    return [dict(r) for r in rows]

