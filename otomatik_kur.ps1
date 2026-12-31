# Windows Görev Zamanlayıcı'ya:
#   1) Sürekli arka plan veri güncellemesini (her 15 dk)
#   2) Her sabah 09:00 günlük teknik analizini
#   3) Her 4 saatte bir (günde 6 kez) 4H Coin İndikatör Taramasını (ALINIR / SATILIR)
# siyah konsol penceresi açmadan (pythonw.exe) ekler.

param(
    [int]$AralikDakika = 15,
    [string]$AnalizSaati = "09:00",
    [int]$CoinTaramaSaat = 4,
    [string]$VeriGorevAdi = "PiyasaTakipOtomatikGuncelleme",
    [string]$AnalizGorevAdi = "PiyasaTakipSabahAnalizi",
    [string]$CoinGorevAdi = "PiyasaTakipCoinTarayici"
)

$ProjeDizini = Split-Path -Parent $MyInvocation.MyCommand.Path
$PythonExe = (Get-Command python -ErrorAction Stop).Source
$PythonDir = Split-Path -Parent $PythonExe
$PythonW = Join-Path $PythonDir "pythonw.exe"
$Runner = if (Test-Path $PythonW) { $PythonW } else { $PythonExe }

$FetcherYolu = Join-Path $ProjeDizini "fetcher.py"
$AnalyzerYolu = Join-Path $ProjeDizini "analyzer.py"
$CoinYolu = Join-Path $ProjeDizini "coin_scanner.py"

$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew `
    -Hidden

# 1) Veri güncelleme (her 15 dk)
$VeriAction = New-ScheduledTaskAction -Execute $Runner -Argument "`"$FetcherYolu`"" -WorkingDirectory $ProjeDizini
$VeriTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
    -RepetitionInterval (New-TimeSpan -Minutes $AralikDakika) `
    -RepetitionDuration (New-TimeSpan -Days 3650)
Register-ScheduledTask -TaskName $VeriGorevAdi -Action $VeriAction -Trigger $VeriTrigger -Settings $Settings -Description "Piyasa verilerini arka planda gunceller." -Force | Out-Null

# 2) Sabah teknik analizi (09:00)
$AnalizAction = New-ScheduledTaskAction -Execute $Runner -Argument "`"$AnalyzerYolu`"" -WorkingDirectory $ProjeDizini
$AnalizTrigger = New-ScheduledTaskTrigger -Daily -At $AnalizSaati
Register-ScheduledTask -TaskName $AnalizGorevAdi -Action $AnalizAction -Trigger $AnalizTrigger -Settings $Settings -Description "Her sabah tum varliklar icin teknik analiz uretir." -Force | Out-Null

# 3) 4H Coin indikatör tarayıcısı (her 4 saatte bir = günde 6 kez)
$CoinAction = New-ScheduledTaskAction -Execute $Runner -Argument "`"$CoinYolu`"" -WorkingDirectory $ProjeDizini
$CoinTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) `
    -RepetitionInterval (New-TimeSpan -Hours $CoinTaramaSaat) `
    -RepetitionDuration (New-TimeSpan -Days 3650)
Register-ScheduledTask -TaskName $CoinGorevAdi -Action $CoinAction -Trigger $CoinTrigger -Settings $Settings -Description "Her 4 saatte bir tum Binance coinlerini indikatorlerle tarar ve ALINIR/SATILIR bildirir." -Force | Out-Null

Write-Host "1) Veri gorevi: '$VeriGorevAdi' (her $AralikDakika dk)" -ForegroundColor Green
Write-Host "2) Sabah analiz: '$AnalizGorevAdi' (her gun $AnalizSaati)" -ForegroundColor Green
Write-Host "3) Coin tarayici: '$CoinGorevAdi' (her $CoinTaramaSaat saatte bir = gunde $([int](24/$CoinTaramaSaat)) kez)" -ForegroundColor Green
