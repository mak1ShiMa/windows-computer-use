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

Any model available on OpenRouter works; type its id into the model box. The default is `deepseek/deepseek-v4.1-flash-1214`. You pay OpenRouter directly for what you use. The cost shown for a run is the change in your key's usage while the run was active, so run one task at a time. The agent works with vision on and stops after the **steps** limit (default 100) or 3 failures in a row. It is also given a few built-in hints, for example how to replace text in a field and not to repeat a failing action.

The agent clicks and types on your real desktop. Do not touch the mouse or keyboard while a run is active, and keep sensitive windows closed.

## Plan, retry, recipes

- **run** decides by itself. A short, simple prompt runs directly. A big prompt (long, numbered steps, several goals) is split automatically into 3 to 6 stages by a cheap model and the stages run one by one; the plan is printed in the log. Unclear cases get one small model call to decide. Turn this off with **auto-plan** under settings, or tick **review the plan before it runs** to approve the plan first.
- **plan** always plans and always shows the plan for editing first. You see the plan, edit it (one stage per line; start a line with `~` for a simple stage that runs on the cheaper model in lightweight mode), and approve it. The stages then run one by one.
- **Retry and escalate:** if a planned stage fails, it is retried once with a stronger model (default Sonnet), within a per-job cost cap. Retries, the cap and both models are under **settings**. Simple prompts, and runs with auto-plan off, never retry on their own.
- **Run memory:** during a planned job, a small SQLite notebook (`runs.db`, table `run_notes`) records what each stage finished, and which actions failed. This summary is added to the prompt of every later stage and of a retry, so the agent does not redo finished work or repeat a failed move. It does not change what the agent remembers inside a single stage; that context belongs to Windows-Use and stays limited.
- **Recipes:** reusable task templates. **recipes** lets you add, edit, delete and load them as the current task. They are stored in `%APPDATA%\wu\recipes.json`.
- The agent is nudged to use its PowerShell tool and file import instead of clicking where it can.

## Tips for better runs

- **One goal per run.** Split big jobs into stages ("import the files", then "add the relationships", then "build the report") and check the result of each before the next.
- **Be specific.** Name the app, the file, the menu or button, and what "done" looks like. Vague multi-point prompts burn steps.
- **Hands off.** Do not move the mouse or type while a run is active; it fights the agent and causes missed clicks.
- **Prefer data over clicking.** If the task needs a lot of data in an app, generate a file and use the app's Import instead of typing or clicking it in.
- **Pick the model for the job.** Small models (Haiku, DeepSeek Flash) are cheap and fine for short tasks; use a stronger model (Sonnet) for long or fiddly ones. Cost depends on the model and the number of steps.
- **Raise `steps`** for long tasks (default 100). The agent also stops after 3 failures in a row.
- **Cost shows n/a?** OpenRouter updates usage with a delay; the total in your OpenRouter dashboard is always right.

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
