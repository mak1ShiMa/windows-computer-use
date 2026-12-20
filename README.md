# wu

A small, quiet desktop app for running [Windows-Use](https://github.com/CursorTouch/Windows-Use) computer-use tasks.
Dark, minimal, one window: a task box, run / stop, a live log, and a usage panel (model, runs, cost per run, total).

## Install: two options

### 1. Installer (no Python needed)

1. Download **wu-setup.exe** from the [latest release](https://github.com/mak1ShiMa/windows-computer-use/releases/latest).
2. Double-click it, choose the install folder, finish.
3. Start **wu** from the Desktop or Start Menu shortcut.

### 2. Script install (needs Python 3.10+)

PowerShell one-liner. It asks for an install folder, sets up a private environment with Windows-Use, and adds shortcuts:

```powershell
irm https://raw.githubusercontent.com/mak1ShiMa/windows-computer-use/main/install.ps1 | iex
```

Or by hand:

```powershell
git clone https://github.com/mak1ShiMa/windows-computer-use.git
cd windows-computer-use
python -m venv .venv
.venv\Scripts\pip install .
.venv\Scripts\wu
```

## First launch

1. Paste your [OpenRouter](https://openrouter.ai) API key.
2. Choose where run logs are kept so tasks can continue later: **on this PC** (local SQLite file) or **in a database** ([Neon](https://neon.tech) Postgres; paste the connection URL).

Credentials are encrypted with Windows DPAPI (bound to your Windows account) in `%APPDATA%\wu\secrets.bin`. Nothing is stored in plain text and nothing is hard-coded. Change them any time under **settings**. **history** reloads earlier tasks and results.

Cost per run is the change in your OpenRouter key's usage while the run is active, so run one task at a time.

## Build the installer yourself

Releases are built by GitHub Actions: push a tag such as `v0.1.0` and `wu-setup.exe` is attached to the release.

For quick iteration build on your own PC (Python 3.10+ and [Inno Setup 6](https://jrsoftware.org/isinfo.php) needed; the script tells you what is missing):

```powershell
scripts\build-local.ps1               # full build -> dist\wu-setup.exe
scripts\build-local.ps1 -NoInstaller -Run   # fastest: just dist\wu\wu.exe, and start it
```

The first run installs tools into `.build`; later runs reuse them and are much faster.

## License

MIT, see [LICENSE](LICENSE).
