# PyInstaller spec: builds dist\wu\ with wu.exe (window; the same exe also runs the agent child process via --run).
from PyInstaller.utils.hooks import collect_all

datas, binaries, hidden = [("../src/wu/assets", "wu/assets")], [], []
# windows_use imports every LLM provider at import time, and several of those libraries load modules, data
# files and native extensions dynamically (litellm, tiktoken, ...), so collect them completely.
PKGS = ("windows_use", "litellm", "tiktoken", "tiktoken_ext", "tokenizers", "openai", "anthropic", "google.genai",
        "mistralai", "groq", "cerebras", "ollama", "deepgram", "elevenlabs", "posthog", "comtypes", "fuzzywuzzy",
        "Levenshtein", "rapidfuzz", "pydantic", "pydantic_core", "certifi", "fastuuid", "uuid_extensions")
for pkg in PKGS:
    try:
        d, b, h = collect_all(pkg)
    except Exception as e:
        print(f"collect_all({pkg}) skipped: {e}")
        continue
    datas += d; binaries += b; hidden += h

hidden += ["wu.app", "wu.setup", "wu.store", "wu.ui", "wu.config", "wu.crash", "wu.runner", "tkinter", "tkinter.ttk", "sqlite3"]
kw = dict(pathex=["../src"], binaries=binaries, datas=datas, hiddenimports=hidden)
a = Analysis(["launch_gui.py"], **kw)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="wu", console=False, icon="star.ico")
COLLECT(exe, a.binaries, a.datas, name="wu")
