# PyInstaller spec: builds dist\wu\ with wu.exe (window) and wu-run.exe (console, hidden by the app).
from PyInstaller.utils.hooks import collect_all

datas, binaries, hidden = [("../src/wu/assets", "wu/assets")], [], []
for pkg in ("windows_use", "mistralai", "comtypes", "uiautomation", "pyautogui", "fuzzywuzzy"):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hidden += h

hidden += ["wu.app", "wu.setup", "wu.store", "wu.ui", "wu.config", "wu.crash", "wu.runner", "tkinter", "tkinter.ttk", "sqlite3"]
kw = dict(pathex=["../src"], binaries=binaries, datas=datas, hiddenimports=hidden)
a1 = Analysis(["launch_gui.py"], **kw)
a2 = Analysis(["launch_run.py"], **kw)
MERGE((a1, "launch_gui", "wu"), (a2, "launch_run", "wu-run"))

pyz1, pyz2 = PYZ(a1.pure), PYZ(a2.pure)
exe1 = EXE(pyz1, a1.scripts, [], exclude_binaries=True, name="wu", console=False, icon="star.ico")
exe2 = EXE(pyz2, a2.scripts, [], exclude_binaries=True, name="wu-run", console=True, icon="star.ico")
COLLECT(exe1, a1.binaries, a1.datas, exe2, a2.binaries, a2.datas, name="wu")
