# wu

A small, quiet desktop app for running [Windows-Use](https://github.com/CursorTouch/Windows-Use) computer-use tasks.
Dark, minimal, one window: a task box, run / stop, a live log, and a usage panel (model, runs, cost per run, total).

## Install

**Installer (recommended).** Download `wu-setup.exe` from the Releases page and run it. Pick the install folder like in any Windows program.

**One command (PowerShell, needs Python 3.10+):**

```powershell
irm https://raw.githubusercontent.com/mak1ShiMa/wu/main/install.ps1 | iex
```

**pip / pipx:**

```powershell
pipx install git+https://github.com/mak1ShiMa/wu.git
wu
```

## First launch

1. Paste your [OpenRouter](https://openrouter.ai) API key.
2. Choose where run logs are kept so tasks can continue later: **on this PC** (local SQLite file) or **in a database** ([Neon](https://neon.tech) Postgres; paste the connection URL).

Credentials are encrypted with Windows DPAPI (bound to your Windows account) in `%APPDATA%\wu\secrets.bin`. Nothing is stored in plain text and nothing is hard-coded. Change them any time under **settings**. **history** reloads earlier tasks and results.

Cost per run is the change in your OpenRouter key's usage while the run is active, so run one task at a time.

## Build the installer

```powershell
packaging\build.ps1
```

Produces `dist\wu\wu.exe` and, if [Inno Setup 6](https://jrsoftware.org/isinfo.php) is installed, `packaging\Output\wu-setup.exe`.

## License

MIT, see [LICENSE](LICENSE).
