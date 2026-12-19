# One-line install (PowerShell):
#   irm https://raw.githubusercontent.com/mak1ShiMa/windows-computer-use/main/install.ps1 | iex
# Asks for an install folder, creates a private Python environment there, installs wu and Windows-Use,
# and adds Start Menu + Desktop shortcuts. Needs Python 3.10+.
$ErrorActionPreference = "Stop"
$Repo = "https://github.com/mak1ShiMa/windows-computer-use.git"
$default = Join-Path $env:LOCALAPPDATA "wu"
$dir = Read-Host "Install folder [$default]"
if (-not $dir) { $dir = $default }
$py = (Get-Command py -ErrorAction SilentlyContinue)
if ($py) { $pyexe = @("py", "-3") } elseif (Get-Command python -ErrorAction SilentlyContinue) { $pyexe = @("python") }
else { throw "Python 3.10+ not found. Install it from python.org (tick 'Add to PATH') and run this again." }
New-Item -ItemType Directory -Force -Path $dir | Out-Null
& $pyexe[0] $pyexe[1..9] -m venv "$dir\venv"
& "$dir\venv\Scripts\python.exe" -m pip install --upgrade pip
& "$dir\venv\Scripts\python.exe" -m pip install "git+$Repo"
$icon = & "$dir\venv\Scripts\python.exe" -c "import wu,os;print(os.path.join(os.path.dirname(wu.__file__),'assets','star.ico'))"
Copy-Item $icon "$dir\star.ico" -Force
$sh = New-Object -ComObject WScript.Shell
foreach ($p in @([Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs"))) {
  $l = $sh.CreateShortcut("$p\wu.lnk")
  $l.TargetPath = "$dir\venv\Scripts\pythonw.exe"; $l.Arguments = "-m wu"; $l.WorkingDirectory = $dir
  $l.IconLocation = "$dir\star.ico"; $l.Save()
}
Write-Host "Installed to $dir. Start 'wu' from the Desktop or Start Menu."
