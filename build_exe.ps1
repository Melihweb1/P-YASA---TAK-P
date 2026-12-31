# Tek dosya PiyasaAnalizTakip.exe derleme betiği (PyInstaller)
$ErrorActionPreference = "Stop"
$Proje = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Proje

python -m PyInstaller `
  --noconfirm `
  --clean `
  --onefile `
  --windowed `
  --name "PiyasaAnalizTakip" `
  --icon "piyasa_takip.ico" `
  --add-data "web;web" `
  --add-data "piyasa_takip.ico;." `
  --hidden-import "pystray._win32" `
  --hidden-import "PIL._tkinter_finder" `
  --hidden-import "cryptography.hazmat.primitives.ciphers.aead" `
  --hidden-import "backtest" `
  --hidden-import "coin_scanner" `
  --hidden-import "crosscheck" `
  --hidden-import "funds" `
  --hidden-import "paper_trader" `
  --hidden-import "security" `
  --hidden-import "turso_adapter" `
  desktop_app.py

Write-Host "EXE hazir: $Proje\dist\PiyasaAnalizTakip.exe" -ForegroundColor Green
