"""First-run / settings dialog: API key, then where run logs live (this PC or Neon)."""
import json, urllib.request
import tkinter as tk
from . import config
from .store import Store
from .ui import BG, FG, DIM, LINE, ACC, FONT, FONT_L, Btn, entry, label, asset


def check_key(key):
    """Returns None if the key works, else an error text."""
    try:
        req = urllib.request.Request("https://openrouter.ai/api/v1/key", headers={"Authorization": "Bearer " + key})
        urllib.request.urlopen(req, timeout=15).read()
        return None
    except urllib.error.HTTPError as e:
        return "OpenRouter rejected this key." if e.code in (401, 403) else f"OpenRouter error {e.code}."
    except Exception as e:
        return f"Could not reach OpenRouter ({e})."


class Setup(tk.Toplevel):
    def __init__(self, parent, first_run):
        super().__init__(parent)
        self.first, self.ok = first_run, False
        self.sec, self.set = config.load_secrets(), config.load_settings()
        self.storage = tk.StringVar(value=self.set.get("storage", "local"))
        self.title("wu · setup" if first_run else "wu · settings")
        self.configure(bg=BG)
        self.geometry("520x640")
        self.resizable(False, False)
        try:
            self.iconbitmap(asset("star.ico"))
        except Exception:
            pass
        if parent.winfo_viewable():  # a dialog tied to a hidden window would stay invisible
            self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True, padx=40, pady=34)
        self.step1()
        self.update()
        self.lift()
        self.focus_force()
        try:
            self.grab_set()
        except tk.TclError:
            pass  # grab is a nicety; never let it stop the dialog
        if self.winfo_exists():
            self.wait_window()

    def clear(self):
        for w in self.body.winfo_children():
            w.destroy()

    def nav(self, back, nxt, nxt_text="next"):
        row = tk.Frame(self.body, bg=BG)
        row.pack(side="bottom", fill="x")
        Btn(row, nxt_text, nxt, True).pack(side="right")
        if back:
            Btn(row, "back", back).pack(side="right", padx=(0, 10))
        self.msg = label(self.body, "", 9, "#e07a7a")
        self.msg.pack(side="bottom", fill="x", pady=(0, 12))

    def step1(self):
        self.clear()
        label(self.body, "✦  welcome" if self.first else "✦  settings", 15, FG).pack(fill="x")
        label(self.body, "openrouter api key", 9).pack(fill="x", pady=(30, 6))
        self.key = entry(self.body, True)
        self.key.pack(fill="x", ipady=7)
        have = bool(self.sec.get("openrouter_api_key"))
        label(self.body, "saved — leave empty to keep it" if have else
              "stored encrypted on this PC (Windows DPAPI), never in plain text", 9).pack(fill="x", pady=(8, 0))
        self.nav(None, self.after_key)

    def after_key(self):
        k = self.key.get().strip()
        if k:
            err = check_key(k)
            if err:
                self.msg.config(text=err)
                return
            self.sec["openrouter_api_key"] = k
        elif not self.sec.get("openrouter_api_key"):
            self.msg.config(text="Enter your OpenRouter API key.")
            return
        self.step2()

    def step2(self):
        self.clear()
        label(self.body, "where should run logs live?", 12, FG, FONT_L).pack(fill="x")
        label(self.body, "so tasks can continue across sessions", 9).pack(fill="x", pady=(2, 22))
        self.opts = {}
        for val, title, sub in (("local", "on this PC", "a small file in your user profile"),
                                ("neon", "in a database", "Neon Postgres — you provide the connection url")):
            f = tk.Frame(self.body, bg=BG, cursor="hand2", highlightthickness=1)
            f.pack(fill="x", pady=5)
            t = label(f, title, 11, FG, FONT_L)
            t.pack(fill="x", padx=16, pady=(10, 0))
            s = label(f, sub, 9)
            s.pack(fill="x", padx=16, pady=(0, 10))
            for w in (f, t, s):
                w.bind("<Button-1>", lambda e, v=val: self.pick(v))
            self.opts[val] = f
        self.pick(self.storage.get())
        self.verbose = tk.BooleanVar(value=bool(self.set.get("verbose")))
        vb = label(self.body, "", 9, DIM, FONT_L)
        vb.pack(fill="x", pady=(16, 0))
        vb.config(cursor="hand2")

        def paint():
            vb.config(text=("☑" if self.verbose.get() else "☐") + "  verbose log  (full debug output, includes open window titles)")
        paint()
        vb.bind("<Button-1>", lambda e: (self.verbose.set(not self.verbose.get()), paint()))
        self.nav(self.step1, self.after_storage)

    def pick(self, v):
        self.storage.set(v)
        for k, f in self.opts.items():
            f.config(highlightbackground=ACC if k == v else LINE)

    def after_storage(self):
        if self.storage.get() == "neon":
            self.step3()
        else:
            self.after_core()

    def after_core(self):
        """First run goes straight to finish; later visits also show the agent options."""
        if self.first:
            self.finish()
        else:
            self.step_agent()

    def step3(self):
        self.clear()
        label(self.body, "neon connection url", 12, FG, FONT_L).pack(fill="x")
        label(self.body, "Neon console → your project → Connect → copy the connection string", 9).pack(fill="x", pady=(2, 24))
        self.url = entry(self.body, True)
        self.url.pack(fill="x", ipady=7)
        label(self.body, "saved — leave empty to keep it" if self.sec.get("neon_url") else
              "postgresql://user:password@ep-….neon.tech/neondb?sslmode=require", 9).pack(fill="x", pady=(8, 0))
        self.nav(self.step2, self.after_url, "next" if not self.first else "finish")

    def after_url(self):
        u = self.url.get().strip()
        if u:
            self.sec["neon_url"] = u
        if not self.sec.get("neon_url", "").startswith("postgres"):
            self.msg.config(text="Enter a postgresql:// connection url.")
            return
        self.after_core()

    def step_agent(self):
        self.clear()
        label(self.body, "agent options", 12, FG, FONT_L).pack(fill="x")
        label(self.body, "used by planned runs (the plan button). leave as is if unsure.", 9).pack(fill="x", pady=(2, 16))
        self.ag = {}
        for key, title, default in (
                ("fast_model", "cheap model for simple stages and the planner", "deepseek/deepseek-v4.1-flash-1214"),
                ("strong_model", "stronger model for the automatic retry", "anthropic/claude-sonnet-5.5"),
                ("max_retries", "automatic retries per stage (0 = never retry)", 1),
                ("cost_cap", "stop retrying after this much spend per job, usd (0 = no cap)", 0.5)):
            label(self.body, title, 9).pack(fill="x", pady=(8, 4))
            e = entry(self.body)
            e.pack(fill="x", ipady=5)
            e.insert(0, str(self.set.get(key, default)))
            self.ag[key] = e
        self.toggles = {}
        for key, text, default in (("auto_plan", "auto-plan: split big prompts into stages by itself", True),
                                   ("review_plan", "review the plan before it runs", False)):
            var = tk.BooleanVar(value=bool(self.set.get(key, default)))
            self.toggles[key] = var
            lb = label(self.body, "", 9, DIM, FONT_L)
            lb.pack(fill="x", pady=(12, 0))
            lb.config(cursor="hand2")

            def paint(lb=lb, var=var, text=text):
                lb.config(text=("☑" if var.get() else "☐") + "  " + text)
            paint()
            lb.bind("<Button-1>", lambda e, var=var, paint=paint: (var.set(not var.get()), paint()))
        self.nav(self.step2 if self.storage.get() != "neon" else self.step3, self.finish, "finish")

    def finish(self):
        mode = self.storage.get()
        if hasattr(self, "ag") and self.ag:
            try:
                self.set["max_retries"] = max(0, int(float(self.ag["max_retries"].get())))
                self.set["cost_cap"] = max(0.0, float(self.ag["cost_cap"].get()))
            except ValueError:
                self.msg.config(text="Retries and cost cap must be numbers.")
                return
            for k in ("fast_model", "strong_model"):
                v = self.ag[k].get().strip()
                if v:
                    self.set[k] = v
            for k, var in self.toggles.items():
                self.set[k] = bool(var.get())
            self.set["planner_model"] = self.set.get("fast_model", "deepseek/deepseek-v4.1-flash-1214")
        if mode == "neon":
            self.msg.config(text="testing connection…", fg=DIM)
            self.update_idletasks()
        try:
            Store(mode, self.sec.get("neon_url")).init()
        except Exception as e:
            self.msg.config(text=f"Storage check failed: {e}"[:160], fg="#e07a7a")
            return
        self.set["storage"] = mode
        self.set["verbose"] = bool(self.verbose.get())
        config.save_secrets(self.sec)
        config.save_settings(self.set)
        self.ok = True
        self.destroy()
