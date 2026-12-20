"""Plan editor and recipe manager windows."""
import json
import tkinter as tk
from . import config
from .ui import BG, FG, DIM, LINE, ACC, FONT, FONT_L, MONO, Btn, entry, label, asset

RECIPES = config.APPDIR / "recipes.json"
SEED = {
    "FileMaker: create table from CSV": (
        "In the open FileMaker Pro file, import the CSV file C:\\path\\to\\data.csv as a new table "
        "(File > Import Records > File). Use the first row as field names. Check that the table and all fields exist."),
    "Notepad smoke test": "Open Notepad and type the text: hello from wu",
}


def load_recipes():
    try:
        return json.loads(RECIPES.read_text(encoding="utf-8"))
    except Exception:
        return dict(SEED)


def save_recipes(d):
    config.APPDIR.mkdir(parents=True, exist_ok=True)
    RECIPES.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")


def _window(parent, title, geo):
    w = tk.Toplevel(parent)
    w.title(title)
    w.configure(bg=BG)
    w.geometry(geo)
    try:
        w.iconbitmap(asset("star.ico"))
    except Exception:
        pass
    return w


def _text(parent, height):
    return tk.Text(parent, height=height, bg=BG, fg=FG, insertbackground=ACC, relief="flat", wrap="word",
                   font=(FONT_L, 10), padx=12, pady=10, highlightthickness=1, highlightbackground=LINE,
                   highlightcolor=ACC)


def plan_dialog(parent, text, on_run):
    """Shows the proposed stages for editing; on_run(stages_text) is called when approved."""
    w = _window(parent, "wu · plan", "680x520")
    label(w, "plan", 13, FG, FONT).pack(fill="x", padx=32, pady=(26, 0))
    label(w, "one stage per line. edit, delete or add lines. start a line with ~ for a simple stage "
             "(runs on the cheaper model).", 9).pack(fill="x", padx=32, pady=(4, 12))
    t = _text(w, 14)
    t.pack(fill="both", expand=True, padx=32)
    t.insert("1.0", text)
    row = tk.Frame(w, bg=BG)
    row.pack(fill="x", padx=32, pady=22)

    def go():
        body = t.get("1.0", "end").strip()
        w.destroy()
        if body:
            on_run(body)
    Btn(row, "run stages", go, True).pack(side="right")
    Btn(row, "cancel", w.destroy).pack(side="right", padx=(0, 10))


def recipes_dialog(parent, on_use):
    w = _window(parent, "wu · recipes", "760x520")
    data = load_recipes()
    label(w, "recipes", 13, FG, FONT).pack(fill="x", padx=32, pady=(26, 0))
    label(w, "reusable task templates. pick one, edit it, save, or use it as the current task.", 9).pack(
        fill="x", padx=32, pady=(4, 12))
    body = tk.Frame(w, bg=BG)
    body.pack(fill="both", expand=True, padx=32)
    lb = tk.Listbox(body, bg=BG, fg=FG, relief="flat", font=(FONT_L, 10), selectbackground=LINE,
                    selectforeground=ACC, highlightthickness=1, highlightbackground=LINE, activestyle="none",
                    width=28, exportselection=False)
    lb.pack(side="left", fill="y")
    right = tk.Frame(body, bg=BG)
    right.pack(side="left", fill="both", expand=True, padx=(18, 0))
    name = entry(right)
    name.pack(fill="x", ipady=5)
    text = _text(right, 12)
    text.pack(fill="both", expand=True, pady=(10, 0))

    def refresh(select=None):
        lb.delete(0, "end")
        for k in data:
            lb.insert("end", k)
        if select in data:
            lb.selection_set(list(data).index(select))

    def show(_=None):
        if lb.curselection():
            k = lb.get(lb.curselection()[0])
            name.delete(0, "end"); name.insert(0, k)
            text.delete("1.0", "end"); text.insert("1.0", data[k])

    def save():
        k = name.get().strip()
        if k:
            data[k] = text.get("1.0", "end").strip()
            save_recipes(data)
            refresh(k)

    def new():
        name.delete(0, "end"); text.delete("1.0", "end"); name.focus_set()

    def delete():
        k = name.get().strip()
        if k in data:
            del data[k]
            save_recipes(data)
            new(); refresh()

    def use():
        body = text.get("1.0", "end").strip()
        if body:
            on_use(body)
            w.destroy()
    lb.bind("<<ListboxSelect>>", show)
    refresh()
    row = tk.Frame(w, bg=BG)
    row.pack(fill="x", padx=32, pady=22)
    Btn(row, "use as task", use, True).pack(side="right")
    Btn(row, "save", save).pack(side="right", padx=(0, 10))
    Btn(row, "delete", delete).pack(side="right", padx=(0, 10))
    Btn(row, "new", new).pack(side="right", padx=(0, 10))
