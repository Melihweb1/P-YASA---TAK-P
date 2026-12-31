@echo off
chcp 65001 >nul
echo Piyasa Analiz Takip icin guvenli HTTPS adresi (Cloudflare Tunnel) baslatiliyor...
echo.
set "CF=cloudflared"
where cloudflared >nul 2>&1 || (
  if exist "C:\Program Files (x86)\cloudflared\cloudflared.exe" set "CF=C:\Program Files (x86)\cloudflared\cloudflared.exe"
  if exist "C:\Program Files\cloudflared\cloudflared.exe" set "CF=C:\Program Files\cloudflared\cloudflared.exe"
)
"%CF%" tunnel --url http://127.0.0.1:8080
pause
