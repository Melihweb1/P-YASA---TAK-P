// Ağ-öncelikli kurtarma Service Worker'ı (v84):
// Site dosyalarını HİÇ önbelleklemez (her zaman canlı sürüm gelir).
// Yalnızca PWA açılışında 502/503/504 veya ağ hatası olursa kullanıcıyı
// ölü tarayıcı hata ekranında bırakmak yerine otomatik uyanma ekranı gösterir.

const RECOVERY_HTML = `<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
  <meta name="theme-color" content="#080c12" />
  <title>Piyasa Analiz Takip — Sunucu Uyanıyor…</title>
  <style>
    * { box-sizing: border-box; }
    html, body {
      margin: 0; padding: 0; min-height: 100vh;
      background: radial-gradient(circle at 50% 18%, rgba(240,185,11,0.14), transparent 52%), #080c12;
      color: #eaecef;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      display: grid; place-items: center;
    }
    .card {
      width: min(360px, 90vw); padding: 30px 24px 24px; border-radius: 16px; text-align: center;
      background: linear-gradient(180deg, rgba(22,27,41,0.96), rgba(13,17,26,0.98));
      border: 1px solid rgba(255,255,255,0.12);
      box-shadow: 0 24px 60px rgba(0,0,0,0.55);
    }
    .brand {
      display: inline-flex; align-items: center; gap: 8px; margin-bottom: 18px;
      font-size: 13px; font-weight: 700; color: #fcd535; letter-spacing: 0.2px;
    }
    .dot {
      width: 9px; height: 9px; border-radius: 3px;
      background: linear-gradient(135deg, #f0b90b, #26a69a);
      box-shadow: 0 0 12px rgba(240,185,11,0.7);
    }
    .spin {
      width: 40px; height: 40px; margin: 0 auto 16px; border-radius: 50%;
      border: 3px solid rgba(240,185,11,0.22); border-top-color: #f0b90b;
      animation: spin 0.85s linear infinite;
    }
    @keyframes spin { to { transform: rotate(360deg); } }
    h1 { margin: 0 0 8px; font-size: 18.5px; font-weight: 800; color: #fff; }
    p { margin: 0 0 16px; font-size: 13px; line-height: 1.5; color: #9aa3b2; }
    .status {
      font-size: 11.8px; color: #6c7584; margin-bottom: 16px;
      font-variant-numeric: tabular-nums;
    }
    button {
      width: 100%; height: 42px;
      background: linear-gradient(90deg, #f0b90b, #fcd535); color: #0b0e11;
      border: none; border-radius: 10px;
      font-size: 13.5px; font-weight: 700; cursor: pointer;
    }
    button:active { opacity: 0.88; }
  </style>
</head>
<body>
  <div class="card">
    <div class="brand"><span class="dot"></span>Piyasa Analiz Takip</div>
    <div class="spin" aria-hidden="true"></div>
    <h1 id="title">Sunucu Uyanıyor…</h1>
    <p id="desc">Sunucu uyku modundan çıkarılıyor. Uygulamayı kapatmana gerek yok, hazır olunca otomatik açılacak.</p>
    <div class="status" id="status">Bağlantı kontrol ediliyor…</div>
    <button type="button" id="retryBtn">Şimdi Tekrar Dene</button>
  </div>
  <script>
    (function () {
      var titleEl = document.getElementById("title");
      var descEl = document.getElementById("desc");
      var statusEl = document.getElementById("status");
      var retryBtn = document.getElementById("retryBtn");
      var startedAt = Date.now();
      var attempts = 0;
      var inFlight = false;
      var timer = null;

      function updateStatus(extra) {
        var sec = Math.max(1, Math.round((Date.now() - startedAt) / 1000));
        if (statusEl) {
          statusEl.textContent = (extra || ("Deneme " + attempts)) + " · " + sec + " sn";
        }
      }

      function schedule(ms) {
        clearTimeout(timer);
        timer = setTimeout(probe, ms);
      }

      function probe() {
        if (inFlight) return;
        if (typeof navigator !== "undefined" && navigator.onLine === false) {
          if (titleEl) titleEl.textContent = "İnternet Bağlantısı Bekleniyor…";
          if (descEl) descEl.textContent = "Bağlantı geldiğinde uygulama otomatik olarak açılacak.";
          updateStatus("Çevrimdışı");
          schedule(2500);
          return;
        }
        inFlight = true;
        attempts++;
        if (titleEl) titleEl.textContent = "Sunucu Uyanıyor…";
        updateStatus("Sunucu kontrol ediliyor (deneme " + attempts + ")");

        var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
        var killer = ctrl ? setTimeout(function () { try { ctrl.abort(); } catch (e) {} }, 9000) : null;

        fetch("/api/ping?wake=" + Date.now(), {
          cache: "no-store",
          credentials: "same-origin",
          signal: ctrl ? ctrl.signal : undefined
        })
          .then(function (res) {
            var ct = (res.headers.get("content-type") || "").toLowerCase();
            if (!res.ok || ct.indexOf("application/json") === -1) return null;
            return res.json().catch(function () { return null; });
          })
          .then(function (data) {
            if (killer) clearTimeout(killer);
            inFlight = false;
            if (data && data.ok && data.ready !== false) {
              updateStatus("Bağlandı, açılıyor…");
              window.location.replace(window.location.pathname + window.location.search);
              return;
            }
            schedule(attempts < 15 ? 2000 : 3000);
          })
          .catch(function () {
            if (killer) clearTimeout(killer);
            inFlight = false;
            schedule(attempts < 15 ? 2000 : 3000);
          });
      }

      if (retryBtn) {
        retryBtn.addEventListener("click", function () {
          clearTimeout(timer);
          inFlight = false;
          probe();
        });
      }
      window.addEventListener("online", function () {
        clearTimeout(timer);
        inFlight = false;
        probe();
      });
      document.addEventListener("visibilitychange", function () {
        if (!document.hidden) {
          clearTimeout(timer);
          inFlight = false;
          probe();
        }
      });

      probe();
    })();
  </script>
</body>
</html>`;

self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.mode !== "navigate") return;

  event.respondWith(
    fetch(req)
      .then((res) => {
        // 302 yönlendirmeleri (opaqueredirect) veya normal 2xx-4xx yanıtları doğrudan geçir
        if (res.type === "opaqueredirect" || res.status < 500) {
          return res;
        }
        return new Response(RECOVERY_HTML, {
          status: 200,
          headers: {
            "Content-Type": "text/html; charset=utf-8",
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
          },
        });
      })
      .catch(() => {
        return new Response(RECOVERY_HTML, {
          status: 200,
          headers: {
            "Content-Type": "text/html; charset=utf-8",
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
          },
        });
      })
  );
});
