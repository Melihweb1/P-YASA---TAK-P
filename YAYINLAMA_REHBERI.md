# 7/24 Yayınlama ve Özel Domain Rehberi

Proje Docker ile **Railway**, **Render** veya herhangi bir **VPS (Hetzner / DigitalOcean / Contabo)** üzerinde 7/24 çalışmaya hazırdır.

## Seçenek 1: Railway (En Kolay, ~5 dk)
1. Bu klasörü özel (private) bir **GitHub** reposuna yükle *(not: `.dockerignore` sayesinde `data/` ve `.master.key` dışarı çıkmaz)*.
2. **Railway.app** → New Project → **Deploy from GitHub Repo** → repo seç (`Dockerfile` otomatik algılanır).
3. **Variables** bölümüne ekle:
   - `PIYASA_MASTER_KEY` = uzun, rastgele gizli anahtar (AES-256-GCM veritabanı şifreleme anahtarı)
   - `PIYASA_HOST` = `0.0.0.0`
4. **Volumes** bölümünden `/app/data` yoluna kalıcı disk bağla (veritabanın restartlarda korunur).
5. **Settings → Networking → Custom Domain** ile kendi `.com` / `.com.tr` domainini bağla (ücretsiz SSL otomatik).

## Seçenek 2: Render (Hazır `render.yaml` ile)
1. GitHub reposunu **Render.com** → New → **Blueprint** olarak bağla.
2. `render.yaml` otomatik olarak Frankfurt sunucusu, `PIYASA_MASTER_KEY` ve `/app/data` kalıcı diski oluşturur.

## Seçenek 3: Kendi VPS Sunucun (Hetzner ~4€/ay)
```bash
docker build -t piyasa-analiz-takip .
docker run -d --name piyasa \
  --restart unless-stopped \
  -p 8080:8080 \
  -e PIYASA_MASTER_KEY="COK_GUCLU_RASTGELE_ANAHTAR" \
  -v /opt/piyasa-data:/app/data \
  piyasa-analiz-takip
```
Ardından önüne **Caddy** veya **Cloudflare** koyarak ücretsiz `https://alanadin.com` adresine bağla.

## İlk Açılış Güvenliği
- İlk kez siteye girdiğinde **Terminal Kurulumu** açılır; kendi güçlü şifreni belirle.
- Ardından **`Alarmlar → Güvenlik & Şifreleme`** panelinden **2FA (Google Authenticator)** özelliğini aç.
- **Not:** Herkese açık yayınlayacaksan yasal uyarı ve SPK kurallarına dikkat et (`ALINIR/SATILIR` sinyalleri yalnızca kişisel takip/teknik analiz amaçlıdır).
