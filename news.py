# -*- coding: utf-8 -*-
"""
Açık RSS kaynaklarından güncel ekonomi/piyasa ve kripto haberleri + temel makro takvim.
"""
import html
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

FEEDS = [
    {"source": "Bloomberg HT", "category": "piyasa", "url": "https://www.bloomberght.com/rss"},
    {"source": "Dünya", "category": "piyasa", "url": "https://www.dunya.com/rss"},
    {"source": "Ekonomim", "category": "piyasa", "url": "https://www.ekonomim.com/rss"},
    {"source": "CoinTelegraph", "category": "coin", "url": "https://cointelegraph.com/rss"},
]

# Genel aylık/dönemsel önemli makro kontrol noktaları (kullanıcı için hızlı rehber)
MACRO_CALENDAR = [
    {"tag": "TCMB", "title": "TCMB Para Politikası Kurulu (Faiz Kararı)", "cadence": "Aylık · Perşembe 14:00", "impact": "Yüksek"},
    {"tag": "TÜİK", "title": "Türkiye Enflasyon (TÜFE) Açıklaması", "cadence": "Her ayın 3'ü · 10:00", "impact": "Yüksek"},
    {"tag": "FED", "title": "ABD Fed FOMC Faiz Kararı", "cadence": "~6 haftada bir · Çarşamba 21:00", "impact": "Yüksek"},
    {"tag": "ABD", "title": "ABD TÜFE (CPI) Enflasyon Verisi", "cadence": "Aylık · 15:30 / 16:30 TSİ", "impact": "Yüksek"},
    {"tag": "ABD", "title": "Tarım Dışı İstihdam (NFP)", "cadence": "Her ayın ilk Cuma günü", "impact": "Orta-Yüksek"},
    {"tag": "BIST", "title": "BIST Şirket Bilanço Dönemleri", "cadence": "Çeyreklik (Şub / May / Ağu / Kas)", "impact": "Orta"},
]

_CACHE = {"ts": 0.0, "items": []}
_CACHE_TTL = 300  # 5 dakika


def _clean_text(s: str) -> str:
    if not s:
        return ""
    s = html.unescape(s)
    s = re.sub(r"<[^>]+>", " ", s)
    return " ".join(s.split())


def _fetch_one(feed: dict) -> list[dict]:
    req = urllib.request.Request(
        feed["url"],
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
    )
    items = []
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            raw = r.read()
        root = ET.fromstring(raw)
        for node in root.findall(".//item")[:14]:
            title = _clean_text(node.findtext("title") or "")
            link = (node.findtext("link") or "").strip()
            pub = (node.findtext("pubDate") or "").strip()
            if not title or not link:
                continue
            items.append({
                "source": feed["source"],
                "category": feed["category"],
                "title": title,
                "link": link,
                "pub_date": pub,
            })
    except Exception:
        pass
    return items


def get_news_payload(category: str = "all", force: bool = False) -> dict:
    now = time.time()
    if force or not _CACHE["items"] or (now - _CACHE["ts"] > _CACHE_TTL):
        collected = []
        with ThreadPoolExecutor(max_workers=4) as ex:
            for res in ex.map(_fetch_one, FEEDS):
                collected.extend(res)
        if collected:
            _CACHE["items"] = collected
            _CACHE["ts"] = now

    cat = (category or "all").lower()
    items = _CACHE["items"] if cat == "all" else [x for x in _CACHE["items"] if x["category"] == cat]
    return {
        "updated_ts": _CACHE["ts"],
        "count": len(items),
        "items": items[:50],
        "calendar": MACRO_CALENDAR,
    }
