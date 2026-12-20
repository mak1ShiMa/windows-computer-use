# PyInstaller spec: builds dist\wu\ with wu.exe (window; the same exe also runs the agent child process via --run).
from PyInstaller.utils.hooks import collect_all

datas, binaries, hidden = [("../src/wu/assets", "wu/assets")], [], []
for pkg in ("windows_use", "mistralai", "comtypes", "uiautomation", "pyautogui", "fuzzywuzzy"):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hidden += h

hidden += ["wu.app", "wu.setup", "wu.store", "wu.ui", "wu.config", "wu.crash", "wu.runner", "tkinter", "tkinter.ttk", "sqlite3"]
kw = dict(pathex=["../src"], binaries=binaries, datas=datas, hiddenimports=hidden)
a = Analysis(["launch_gui.py"], **kw)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="wu", console=False, icon="star.ico")
COLLECT(exe, a.binaries, a.datas, name="wu")
