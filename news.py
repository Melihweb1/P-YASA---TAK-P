# -*- coding: utf-8 -*-
"""
Açık RSS kaynaklarından güncel ekonomi/piyasa ve kripto haberleri +
dinamik geri sayımlı ekonomik takvim (Investing tarzı önem derecesi).
"""
import calendar
import html
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

FEEDS = [
    {"source": "Bloomberg HT", "category": "piyasa", "url": "https://www.bloomberght.com/rss"},
    {"source": "Dünya", "category": "piyasa", "url": "https://www.dunya.com/rss"},
    {"source": "Ekonomim", "category": "piyasa", "url": "https://www.ekonomim.com/rss"},
    {"source": "CoinTelegraph", "category": "coin", "url": "https://cointelegraph.com/rss"},
]


def _next_business_day(d: date) -> date:
    while d.weekday() >= 5:  # Cts/Paz -> Pazartesi
        d += timedelta(days=1)
    return d


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    cal = calendar.monthcalendar(year, month)
    hits = [wk[weekday] for wk in cal if wk[weekday] != 0]
    if n < 0:
        return date(year, month, hits[n])
    return date(year, month, hits[min(n - 1, len(hits) - 1)])


def _next_monthly_day(today: date, day_num: int, business: bool = True) -> date:
    for offset in (0, 1):
        y = today.year + (today.month - 1 + offset) // 12
        m = (today.month - 1 + offset) % 12 + 1
        last_d = calendar.monthrange(y, m)[1]
        cand = date(y, m, min(day_num, last_d))
        if business:
            cand = _next_business_day(cand)
        if cand >= today:
            return cand
    return today


def _next_monthly_weekday(today: date, weekday: int, n: int) -> date:
    for offset in (0, 1):
        y = today.year + (today.month - 1 + offset) // 12
        m = (today.month - 1 + offset) % 12 + 1
        cand = _nth_weekday(y, m, weekday, n)
        if cand >= today:
            return cand
    return today


def _next_quarter_month_start(today: date, months=(2, 5, 8, 11)) -> date:
    for offset in range(0, 13):
        y = today.year + (today.month - 1 + offset) // 12
        m = (today.month - 1 + offset) % 12 + 1
        if m in months:
            cand = _next_business_day(date(y, m, 1))
            if cand >= today:
                return cand
    return today


def build_macro_calendar() -> list[dict]:
    """Yaklaşan tahmini makro olayları önem derecesi (1-3 yıldız) ve geri sayımla döndürür."""
    # TSİ (+03:00) bugünü kullan
    today = (datetime.now(timezone.utc) + timedelta(hours=3)).date()
    events = [
        {
            "tag": "TÜİK",
            "region": "tr",
            "title": "Türkiye Enflasyon (TÜFE)",
            "cadence": "Her ayın 3'ü · 10:00 TSİ",
            "impact": "Yüksek",
            "stars": 3,
            "note": "Faiz beklentisi, BIST bankalar ve USD/TRY üzerinde doğrudan etkili.",
            "next": _next_monthly_day(today, 3, business=True),
        },
        {
            "tag": "TCMB",
            "region": "tr",
            "title": "TCMB Faiz Kararı (PPK)",
            "cadence": "Aylık (tahmini) · Perşembe 14:00 TSİ",
            "impact": "Yüksek",
            "stars": 3,
            "note": "TL mevduat/para piyasası fonları, kredi maliyeti ve BIST için kritik.",
            "next": _next_monthly_weekday(today, calendar.THURSDAY, 3),
        },
        {
            "tag": "ABD",
            "region": "global",
            "title": "Tarım Dışı İstihdam (NFP)",
            "cadence": "Her ayın ilk Cuması · 15:30/16:30 TSİ",
            "impact": "Yüksek",
            "stars": 3,
            "note": "Altın, dolar endeksi ve Bitcoin'de anlık sert dalgalanma yaratabilir.",
            "next": _next_monthly_weekday(today, calendar.FRIDAY, 1),
        },
        {
            "tag": "ABD",
            "region": "global",
            "title": "ABD Enflasyon (CPI)",
            "cadence": "Her ay ~13'ü · 15:30/16:30 TSİ",
            "impact": "Yüksek",
            "stars": 3,
            "note": "Fed faiz patikasını belirleyen en önemli küresel veri.",
            "next": _next_monthly_day(today, 13, business=True),
        },
        {
            "tag": "FED",
            "region": "global",
            "title": "ABD Fed FOMC Faiz Kararı",
            "cadence": "~6 haftada bir · Çarşamba 21:00/22:00 TSİ",
            "impact": "Yüksek",
            "stars": 3,
            "note": "Tüm riskli varlıklar (Nasdaq, BIST, Kripto, Altın) için yön belirleyici.",
            "next": _next_monthly_weekday(today, calendar.WEDNESDAY, 4),
        },
        {
            "tag": "KRİPTO",
            "region": "coin",
            "title": "BTC / ETH Aylık Opsiyon Vadesi",
            "cadence": "Her ayın son Cuması · 11:00 TSİ",
            "impact": "Orta-Yüksek",
            "stars": 2,
            "note": "Vade günlerinde sahte kırılım ve likidite süpürmesi riski artar.",
            "next": _next_monthly_weekday(today, calendar.FRIDAY, -1),
        },
        {
            "tag": "BIST",
            "region": "tr",
            "title": "BIST Şirket Bilanço Sezonu",
            "cadence": "Çeyreklik (Şub / May / Ağu / Kas)",
            "impact": "Orta",
            "stars": 2,
            "note": "Hisse bazında sert açılış/kapanış hareketleri oluşturur.",
            "next": _next_quarter_month_start(today),
        },
    ]

    out = []
    for ev in events:
        days_left = (ev["next"] - today).days
        if days_left == 0:
            cd = "Bugün"
        elif days_left == 1:
            cd = "Yarın"
        else:
            cd = f"{days_left} gün sonra"
        out.append({
            "tag": ev["tag"],
            "region": ev["region"],
            "title": ev["title"],
            "cadence": ev["cadence"],
            "impact": ev["impact"],
            "stars": ev["stars"],
            "note": ev["note"],
            "next_date": ev["next"].isoformat(),
            "days_left": days_left,
            "countdown": cd,
        })
    out.sort(key=lambda x: (x["days_left"], -x["stars"]))
    return out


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
        "calendar": build_macro_calendar(),
    }
