# Piyasa Takip Paneli

BIST 30, BIST 100, Kripto (Coin), Altın & Değerli Madenler, Döviz, ABD Hisseleri ve Endeksleri tek yerde takip eden, günlük veri arşivleyen yerel web paneli.

## Özellikler
- **Kategoriye özel katı filtreleme ve arama:** `BIST 30`, `BIST 100`, `Coin`, `Altın & Maden`, `Döviz`, `ABD Hisseleri`, `Endeksler` ve `Favorilerim` butonlarından birini seçtiğinizde arama kutusu **yalnızca seçili kategori içinde** arar. (Örn. `BIST 30` seçiliyken `coin` veya `btc` yazdığınızda coinler listelenmez.)
- **Türkçe uyumlu arama:** `tüpraş`, `tupras`, `TÜPRAŞ`, `TUPRS` gibi tüm yazımlar eşleşir.
- **Günlük veri kaydı:** Her güncelleme yerel SQLite veritabanına (`data/piyasa.db`) ve Excel uyumlu günlük CSV dosyasına (`data/gunluk_ozet_YYYY-MM-DD.csv`) kaydedilir.
- **Detay grafik:** Herhangi bir satıra tıklayarak günlük kapanış grafiğini ve geçmiş kayıtları görüntüleyebilirsiniz.
- **Sıfır ek kurulum:** Yalnızca Python standart kütüphanesi kullanır.

## Dosyalar
- `baslat.bat` — Paneli başlatır ve tarayıcıda `http://127.0.0.1:8080` adresini açar.
- `guncelle.bat` — Verileri tek tıkla günceller.
- `otomatik_kur.ps1` — Windows Görev Zamanlayıcı'ya günlük otomatik güncelleme görevi ekler.
- `assets.py` — Takip edilen tüm hisse, coin, döviz ve altınların kataloğu.
- `fetcher.py` — Binance (CoinGecko yedekli) ve Yahoo Finance üzerinden veri çeken script.
- `db.py` — SQLite veritabanı ve katı arama/filtreleme katmanı.
- `server.py` — Yerel HTTP API ve web sunucusu.
- `web/` — Arayüz dosyaları (`index.html`, `styles.css`, `app.js`).

## Günlük Otomasyon Kurulumu (İsteğe Bağlı)
PowerShell'i proje klasöründe açıp çalıştırın:
```powershell
.\otomatik_kur.ps1 -Saat "18:30"
```
Böylece bilgisayarınız açık olduğu her gün saat 18:30'da veriler otomatik olarak çekilip arşivlenir.

## Sonraki Geliştirme Fikirleri
1. Hedef fiyat / yüzde değişim alarmları (Windows bildirimi veya Telegram bot)
2. Portföy / maliyet - kâr/zarar takibi
3. Hareketli ortalama (MA), RSI gibi teknik göstergeler
4. Web panelini Cloudflare / Vercel veya VPS üzerinde özel domain ile yayınlama
