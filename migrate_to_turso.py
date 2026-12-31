# -*- coding: utf-8 -*-
"""
Yerel data/piyasa.db veritabanındaki tüm hesapları (adminmelih, abi),
sanal 100.000 TL işlemlerini (ALGO, TRX, UNI), alarmları, portföyü,
36 popüler fonu ve piyasa fiyatlarını ortak Turso bulut veritabanına taşır.

Kullanım:
  1) TURSO_DATABASE_URL ve TURSO_AUTH_TOKEN ortam değişkenlerini (veya data/.turso.env dosyasını) ayarla.
  2) python migrate_to_turso.py
"""
import os
import sqlite3
import sys

from db import DATA_DIR, DB_PATH, _load_turso_credentials, init_db
from turso_adapter import TursoConnection

TABLES_TO_SYNC = [
    "auth_users",
    "app_settings",
    "assets",
    "latest_prices",
    "daily_analysis",
    "coin_signals",
    "funds",
    "cross_checks",
    "alarms",
    "portfolio_positions",
    "paper_accounts",
    "paper_positions",
    "paper_trades",
]


def migrate() -> None:
    url, token = _load_turso_credentials()
    if not url or not token:
        print("HATA: TURSO_DATABASE_URL ve TURSO_AUTH_TOKEN eksik!")
        print(f"data/.turso.env dosyasına yazabilir veya ortam değişkeni olarak verebilirsin ({DATA_DIR}).")
        sys.exit(1)
    if not os.path.isfile(DB_PATH):
        print(f"HATA: Yerel veritabanı bulunamadı: {DB_PATH}")
        sys.exit(1)

    print("1) Turso şeması hazırlanıyor...")
    init_db()

    remote = TursoConnection(url, token, timeout=30)
    local = sqlite3.connect(DB_PATH)
    local.row_factory = sqlite3.Row

    try:
        for table in TABLES_TO_SYNC:
            exists = local.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            ).fetchone()
            if not exists:
                continue
            rows = local.execute(f"SELECT * FROM {table}").fetchall()
            if not rows:
                print(f"  [ATLA] {table}: 0 satır")
                continue
            cols = list(rows[0].keys())
            col_list = ", ".join(cols)
            q_marks = ", ".join("?" for _ in cols)
            sql = f"INSERT OR REPLACE INTO {table} ({col_list}) VALUES ({q_marks})"
            payload = [[r[c] for c in cols] for r in rows]
            remote.executemany(sql, payload)
            print(f"  [OK]   {table}: {len(payload)} satır aktarıldı")
    finally:
        local.close()

    print("\nAktarım tamamlandı! Hem PC hem Render artık aynı ortak bulut veritabanını kullanabilir.")


if __name__ == "__main__":
    migrate()
