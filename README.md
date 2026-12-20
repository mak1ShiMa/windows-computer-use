<p align="center"><img src="assets/banner.png" alt="Windows Computer Use by Mak1ShiMa" width="100%"></p>

# Windows Computer Use

**by Mak1ShiMa**

A small, quiet desktop app that lets an AI model use your Windows PC for you. Describe a task, press **run**, and watch the live log. It is a simple dark window around [Windows-Use](https://github.com/CursorTouch/Windows-Use), with a usage panel (model, runs, cost per run, total) and optional run history so work can continue across sessions.

## Install

Pick one.

### 1. Installer (no Python needed)

1. Download **wu-setup.exe** from the [latest release](https://github.com/mak1ShiMa/windows-computer-use/releases/latest).
2. Double-click it, choose the install folder, finish.
3. Start **wu** from the Desktop or Start Menu shortcut.

> **Windows SmartScreen:** the installer is not code-signed yet, so Windows may say "Windows protected your PC". Click **More info**, then **Run anyway**.

### 2. Script (needs Python 3.10+)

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
2. Choose where run logs are kept: **on this PC** (a local SQLite file) or **in a database** ([Neon](https://neon.tech) Postgres; paste the connection URL).

Credentials are encrypted with Windows DPAPI, bound to your Windows account, in `%APPDATA%\wu\secrets.bin`. Nothing is stored in plain text and nothing is hard-coded. Change them any time under **settings**. **history** reloads earlier tasks and results.

If something goes wrong at startup, the error is written to `%APPDATA%\wu\crash.log`. Every run also keeps its full log in `%APPDATA%\wu\runs\`.

## Models and cost

Any model available on OpenRouter works; type its id into the model box. The default is `deepseek/deepseek-v4.1-flash-1214`. You pay OpenRouter directly for what you use. The cost shown for a run is the change in your key's usage while the run was active, so run one task at a time. The agent works with vision on and stops after 100 steps or 3 failures in a row.

The agent clicks and types on your real desktop. Do not touch the mouse or keyboard while a run is active, and keep sensitive windows closed.

## Uninstall

- **Installer:** Windows Settings → Apps → wu → Uninstall.
- **Script install:** delete the install folder and the `wu` shortcuts on the Desktop and in the Start Menu.
- To also remove saved credentials and history, delete `%APPDATA%\wu`.

## Build from source

Releases are built by GitHub Actions when a tag such as `v0.1.0` is pushed. To build on your own PC (Python 3.10+ and [Inno Setup 6](https://jrsoftware.org/isinfo.php); the script tells you what is missing):

```powershell
scripts\build-local.ps1                      # full build -> dist\wu-setup.exe
scripts\build-local.ps1 -NoInstaller -Run    # fastest: just dist\wu\wu.exe, and start it
```

## License

MIT, see [LICENSE](LICENSE). Copyright (c) 2026 mak1ShiMa. Built on [Windows-Use](https://github.com/CursorTouch/Windows-Use) by CursorTouch (MIT).
