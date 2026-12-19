# Builds the Windows installer: Setup\wu-setup.exe. Needs Python 3.10+ and (optionally) Inno Setup 6.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
python -m venv .build
& .build\Scripts\python.exe -m pip install --upgrade pip pyinstaller
& .build\Scripts\python.exe -m pip install .
Set-Location packaging
& ..\.build\Scripts\pyinstaller.exe wu.spec --noconfirm --distpath ..\dist --workpath ..\build
$iscc = Get-Command iscc -ErrorAction SilentlyContinue
if (-not $iscc) { $iscc = "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" } else { $iscc = $iscc.Source }
if (Test-Path $iscc) { & $iscc installer.iss; Write-Host "Installer: packaging\Output\wu-setup.exe" }
else { Write-Host "Built dist\wu\wu.exe. Install Inno Setup 6 and re-run to make the installer." }
