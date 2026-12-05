# copyg dukkan programi paketini derler (Windows, PowerShell).
# Calistirma (depo klasorunde):
#   powershell -ExecutionPolicy Bypass -File araclar\paket_yap.ps1 -Surum 2.1.0
# Cikti: dist\copyg-program-<surum>.zip ve SHA-256 ozeti.
# Paket: sayac_gui.exe, fiyatlar.json, KULLANIM.txt, KURULUM_NOTU.txt,
#        SumatraPDF.exe (bulunursa). ayarlar.json KONMAZ: program ilk acilista
#        kendisi olusturur (adres https://copyg.tech, anahtar bos).
param([Parameter(Mandatory = $true)][string]$Surum)

$ErrorActionPreference = "Stop"
$kok = Split-Path -Parent $PSScriptRoot
Set-Location $kok

function Adim($metin) { Write-Host ""; Write-Host "==> $metin" -ForegroundColor Cyan }
function Dur($metin) { Write-Host ""; Write-Host "DURDU: $metin" -ForegroundColor Red; exit 1 }

Adim "1/6 Depo ve Python kontrolu"
if ($Surum -notmatch '^\d+\.\d+\.\d+$') { Dur "Surum 1.2.3 biciminde olmali." }
$dal = (git rev-parse --abbrev-ref HEAD).Trim()
if ($dal -ne "main") { Dur "main dalinda degilsin ($dal). Once: git checkout main; git pull" }
if (git status --porcelain --untracked-files=no) { Dur "Depoda kaydedilmemis degisiklik var (git status)." }
git log -1 --format="Derlenen commit: %h %s"
python --version
if ($LASTEXITCODE -ne 0) { Dur "Python bulunamadi." }

Adim "2/6 Paketler (pypdf, Pillow, pypdfium2, olefile, pywin32, tkinterdnd2, PyInstaller)"
python -m pip install -r gereksinimler-test.txt tkinterdnd2 pyinstaller
if ($LASTEXITCODE -ne 0) { Dur "Paket kurulumu basarisiz." }

Adim "3/6 Butun testler (biri bile kalirsa paket yapilmaz)"
python -m unittest test_hesap test_yazdir test_baglanti test_ayarlar test_dukkan sunucu.test_sunucu sunucu.test_dukkan
if ($LASTEXITCODE -ne 0) { Dur "Testler gecmedi; cikti yukarida." }

Adim "4/6 EXE derleniyor (PyInstaller)"
python -m PyInstaller --noconfirm --clean sayac_gui.spec
if ($LASTEXITCODE -ne 0 -or -not (Test-Path "dist\sayac_gui.exe")) { Dur "Derleme basarisiz." }

Adim "5/6 Paket klasoru"
$ad = "copyg-program-$Surum"
$klasor = Join-Path "dist" $ad
if (Test-Path $klasor) { Remove-Item -Recurse -Force $klasor }
New-Item -ItemType Directory $klasor | Out-Null
Copy-Item "dist\sayac_gui.exe", "fiyatlar.json", "KULLANIM.txt", "KURULUM_NOTU.txt" $klasor
$sumatra = @(
    "$env:LOCALAPPDATA\SumatraPDF\SumatraPDF.exe",
    "$env:ProgramFiles\SumatraPDF\SumatraPDF.exe",
    "${env:ProgramFiles(x86)}\SumatraPDF\SumatraPDF.exe",
    (Join-Path $kok "SumatraPDF.exe")
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if ($sumatra) {
    Copy-Item $sumatra (Join-Path $klasor "SumatraPDF.exe")
    Set-Content -Encoding UTF8 (Join-Path $klasor "SumatraPDF-LISANS.txt") @(
        "SumatraPDF, Krzysztof Kowalczyk ve katkicilarin ozgur yazilimidir (GPLv3).",
        "Kaynak kodu: https://github.com/sumatrapdfreader/sumatrapdf",
        "copyg programi baski icin onu ayri bir program olarak calistirir.")
    Write-Host "SumatraPDF eklendi: $sumatra"
} else {
    Write-Host "UYARI: SumatraPDF bulunamadi; paket onsuz yapildi (baski icin dukkanda kurulmali)." -ForegroundColor Yellow
}

Adim "6/6 ZIP ve SHA-256"
$zip = Join-Path "dist" "$ad.zip"
if (Test-Path $zip) { Remove-Item -Force $zip }
Compress-Archive -Path "$klasor\*" -DestinationPath $zip
$ozet = (Get-FileHash -Algorithm SHA256 $zip).Hash.ToLower()
$boyut = [math]::Round((Get-Item $zip).Length / 1MB, 1)
Write-Host ""
Write-Host "HAZIR: $((Resolve-Path $zip).Path)" -ForegroundColor Green
Write-Host "Boyut: $boyut MB"
Write-Host "SHA-256: $ozet"
Write-Host "Denemek icin: $klasor\sayac_gui.exe dosyasini ac."
