<# Builds wu-setup.exe on this PC. First run installs tools into .build (a few minutes);
   repeat runs reuse them and PyInstaller's cache, so they are much faster.
   Usage:  scripts\build-local.ps1            full build -> dist\wu-setup.exe
           scripts\build-local.ps1 -NoInstaller   only dist\wu\wu.exe (fastest, no Inno Setup needed)
           scripts\build-local.ps1 -Run           also start the built app
           scripts\build-local.ps1 -VerifyInstaller   also installs the setup silently into a temp folder, runs the
                                                       self-check on that installed copy, and uninstalls it
           scripts\build-local.ps1 -Clean         discard caches and rebuild everything #>
param([switch]$NoInstaller, [switch]$Run, [switch]$Clean, [switch]$VerifyInstaller)
$ErrorActionPreference = "Stop"
$sw = [Diagnostics.Stopwatch]::StartNew()
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

# 1. Python 3.10+
$py = $null
foreach ($c in @("python", "py")) { if (Get-Command $c -ErrorAction SilentlyContinue) { $py = $c; break } }
if (-not $py) { throw "Python not found. Install Python 3.10+ from python.org (tick 'Add python.exe to PATH') or run: winget install Python.Python.3.12" }
$ver = & $py -c "import sys;print('%d.%d' % sys.version_info[:2])"
if ([version]$ver -lt [version]"3.10") { throw "Python $ver is too old, need 3.10+." }

# 2. Inno Setup 6 (only for the installer)
$iscc = $null
if (-not $NoInstaller) {
  $cands = @((Get-Command iscc -ErrorAction SilentlyContinue).Source,
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe")
  $iscc = $cands | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
  if (-not $iscc) { throw "Inno Setup 6 not found. Install it with: winget install JRSoftware.InnoSetup`n(or run with -NoInstaller to only build dist\wu\wu.exe)" }
}

# 3. Reusable venv; reinstall only when pyproject.toml changed
if ($Clean) { Remove-Item -Recurse -Force .build, build, dist -ErrorAction SilentlyContinue }
$vpy = ".build\Scripts\python.exe"
if (-not (Test-Path $vpy)) { & $py -m venv .build }
$stamp = ".build\deps.stamp"
$hash = (Get-FileHash pyproject.toml).Hash
if (-not (Test-Path $stamp) -or (Get-Content $stamp) -ne $hash) {
  Write-Host "Installing build dependencies (first run or pyproject changed)..."
  $ErrorActionPreference = "Continue"   # pip writes warnings to stderr; do not treat them as errors
  & $vpy -m pip install --upgrade pip pyinstaller
  $log = Join-Path $env:TEMP "wu-pip.log"
  & $vpy -m pip install -e . 2>&1 | Tee-Object -FilePath $log | Out-Host   # editable: always builds the current src\
  if ($LASTEXITCODE -ne 0) {
    Write-Host "`n--- pip failed. Relevant lines: ---"
    Select-String -Path $log -Pattern "DO NOT MATCH|Expected sha256|Got |ERROR" -Context 2,2 | Select-Object -First 12 | Out-Host
    Write-Host "PIP_REQUIRE_HASHES='$env:PIP_REQUIRE_HASHES'  (should be empty; this project does not use hashes)"
    & $vpy -m pip config list
    Write-Host "`nA corrupt cached download is the usual cause. Purging the pip cache and retrying once without cache..."
    & $vpy -m pip cache purge
    & $vpy -m pip install --no-cache-dir -e . 2>&1 | Tee-Object -FilePath $log | Out-Host
    if ($LASTEXITCODE -ne 0) {
      Select-String -Path $log -Pattern "DO NOT MATCH|Expected sha256|Got |ERROR" -Context 2,2 | Select-Object -First 12 | Out-Host
      throw "pip install failed twice. Log: $log. If the hash error repeats, a proxy/antivirus may be altering downloads; try another network or pause it."
    }
  }
  $ErrorActionPreference = "Stop"
  Set-Content $stamp $hash
}

# 4. PyInstaller (incremental; build\ is kept between runs)
Write-Host "Building app..."
Push-Location packaging
$args = @("wu.spec", "--noconfirm", "--distpath", "..\dist", "--workpath", "..\build")
if ($Clean) { $args += "--clean" }
& "..\.build\Scripts\pyinstaller.exe" @args
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "PyInstaller failed" }

# 4b. Smoke test: the built exe must be able to import the agent (catches missing bundled modules)
Write-Host "Self-check..."
$chk = Join-Path $env:TEMP "wu-selfcheck.txt"
Remove-Item $chk -ErrorAction SilentlyContinue
$p = Start-Process "..\dist\wu\wu.exe" -ArgumentList "--selfcheck", "`"$chk`"" -Wait -PassThru
if ($p.ExitCode -ne 0) {
  Pop-Location
  if (Test-Path $chk) { Get-Content $chk | Select-Object -Last 25 }
  throw "Self-check failed: the built app cannot import the agent (see the error above). Not building the installer."
}
Write-Host "Self-check ok."

# 5. Installer
if ($iscc) {
  Write-Host "Building installer..."
  & $iscc /Q installer.iss
  if ($LASTEXITCODE -ne 0) { Pop-Location; throw "Inno Setup failed" }
}
if ($iscc -and $VerifyInstaller) {
  Write-Host "Verifying the installed layout (separate test installer, your real install is not touched)..."
  & $iscc /Q /DTEST=1 installer.iss
  if ($LASTEXITCODE -ne 0) { Pop-Location; throw "Inno Setup (test build) failed" }
  $test = Join-Path $env:TEMP "wu-install-test"
  Remove-Item -Recurse -Force $test -ErrorAction SilentlyContinue
  Start-Process (Join-Path $root "dist\wu-setup-test.exe") -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/TASKS=", "/DIR=`"$test`"" -Wait
  $chk2 = Join-Path $env:TEMP "wu-selfcheck-installed.txt"
  Remove-Item $chk2 -ErrorAction SilentlyContinue
  $p2 = Start-Process "$test\wu.exe" -ArgumentList "--selfcheck", "`"$chk2`"" -Wait -PassThru
  if (Test-Path "$test\unins000.exe") { Start-Process "$test\unins000.exe" -ArgumentList "/VERYSILENT" -Wait }
  Remove-Item (Join-Path $root "dist\wu-setup-test.exe") -ErrorAction SilentlyContinue
  if ($p2.ExitCode -ne 0) {
    Pop-Location
    Write-Host "dist copy:";      if (Test-Path $chk) { Get-Content $chk | Select-Object -First 8 }
    Write-Host "installed copy:"; if (Test-Path $chk2) { Get-Content $chk2 | Select-Object -Last 25 }
    throw "Self-check failed on the INSTALLED copy: the installer or the files in dist\wu are damaged."
  }
  Write-Host "Installed-copy self-check ok."
}
Pop-Location
$sw.Stop()
Write-Host ("Done in {0:n0}s." -f $sw.Elapsed.TotalSeconds)
if ($iscc) { Write-Host "Installer: $root\dist\wu-setup.exe" } else { Write-Host "App: $root\dist\wu\wu.exe" }
if ($Run) { Start-Process "$root\dist\wu\wu.exe" }
