@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Gunluk piyasa verileri guncelleniyor...
python fetcher.py
echo.
pause
