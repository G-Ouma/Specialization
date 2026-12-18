# Build the Windows installer. Run from the Sales Reporter folder in PowerShell:
#     .\packaging\build_windows.ps1
# Needs Python with the app's requirements installed, and Inno Setup 6 (https://jrsoftware.org/isdl.php).
# Result: installer_output\SalesReporter-Setup-<version>.exe
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

$version = (Select-String -Path "app\version.py" -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value
Write-Host "Building Daily Sales Reporter $version"

if (-not (Test-Path "app\licence_public_key.pem")) {
    Write-Warning "app\licence_public_key.pem is missing: this build will have licensing switched off. Run 'python tools\licence_admin.py init' first for a release."
}

python -m pip install --quiet --upgrade pyinstaller
python -m PyInstaller packaging\sales_reporter.spec --noconfirm --clean
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$iscc = (Get-Command iscc.exe -ErrorAction SilentlyContinue).Source
if (-not $iscc) {
    $iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") |
        Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $iscc) { throw "Inno Setup 6 not found. Install it from https://jrsoftware.org/isdl.php" }

& $iscc "/DAppVersion=$version" packaging\installer.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
Write-Host "Done: installer_output\SalesReporter-Setup-$version.exe"
