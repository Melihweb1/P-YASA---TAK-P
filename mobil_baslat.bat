@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PIYASA_HOST=0.0.0.0
set PIYASA_PORT=8080
echo Piyasa Takip (Bilgisayar + Mobil Wi-Fi) baslatiliyor...
python server.py
pause
