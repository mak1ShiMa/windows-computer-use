import os, sys, json, re, time, queue, threading, subprocess, tempfile, socket, urllib.request
import tkinter as tk
from tkinter import ttk

from . import config
from .store import Store
from .setup import Setup
from .ui import BG, FG, DIM, LINE, ACC, FONT, FONT_L, MONO, Btn, label, asset

MODELS = ["deepseek/deepseek-v4.1-flash-1214", "anthropic/claude-haiku-5.5", "anthropic/claude-sonnet-5.5"]
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
NOWIN = 0x08000000  # CREATE_NO_WINDOW


def or_usage(key):
    """Total spend (USD) of this OpenRouter key so far."""
    try:
        req = urllib.request.Request("https://openrouter.ai/api/v1/key", headers={"Authorization": "Bearer " + key})
        return float(json.loads(urllib.request.urlopen(req, timeout=20).read())["data"]["usage"])
    except Exception:
        return None


def runner_cmd(model, taskfile):
    if getattr(sys, "frozen", False):
        return [os.path.join(os.path.dirname(sys.executable), "wu-run.exe"), model, taskfile]
    py = re.sub(r"pythonw(\.exe)?$", "python.exe", sys.executable, flags=re.I)
    return [py, "-m", "wu.runner", model, taskfile]


class App(tk.Tk):
    ok = True

    def report_callback_exception(self, exc, val, tb):
        import traceback
        from . import crash
        crash._hook(exc, val, tb)
        try:
            self.log("\nerror: " + "".join(traceback.format_exception_only(exc, val)) + f"(see {config.APPDIR / 'crash.log'})\n")
        except Exception:
            pass

    def __init__(self):
        super().__init__()
        self.withdraw()
        self.title("wu")
        self.configure(bg=BG)
        self.geometry("760x820")
        self.minsize(560, 600)
        try:
            self.iconbitmap(asset("star.ico"))
        except Exception:
            pass
        if not config.is_configured():
            if not Setup(self, True).ok:
                self.ok = False
                self.destroy()
                return
        self.deiconify()
        self.q, self.proc, self.stopped = queue.Queue(), None, False
        self.session_runs, self.last_cost = 0, None
        self.settings = config.load_settings()
        self.model = tk.StringVar(value=self.settings.get("model", MODELS[0]))
        self.totals = {"runs": 0, "cost": 0.0}
        self._load_cfg()
        self._build()
        self.after(100, self._pump)

    def _load_cfg(self):
        self.sec = config.load_secrets()
        self.settings = config.load_settings()
        self.store = Store(self.settings.get("storage", "local"), self.sec.get("neon_url"))
        threading.Thread(target=self._load_totals, daemon=True).start()

    # ---------- UI ----------
    def _build(self):
        pad = 44
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=pad, pady=(34, 0))
        tk.Label(head, text="✦", font=(FONT_L, 15), fg=ACC, bg=BG).pack(side="left")
        tk.Label(head, text="  wu", font=(FONT, 15), fg=FG, bg=BG).pack(side="left")
        self.status = tk.Label(head, text="idle", font=(FONT, 10), fg=DIM, bg=BG)
        self.status.pack(side="right")
        for text, cmd in (("settings", self.open_settings), ("history", self.open_history)):
            b = tk.Label(head, text=text, font=(FONT, 10), fg=DIM, bg=BG, cursor="hand2")
            b.pack(side="right", padx=(0, 18))
            b.bind("<Button-1>", lambda e, c=cmd: c())
            b.bind("<Enter>", lambda e, b=b: b.config(fg=ACC))
            b.bind("<Leave>", lambda e, b=b: b.config(fg=DIM))

        label(self, "task", 9).pack(fill="x", padx=pad, pady=(34, 6))
        self.prompt = tk.Text(self, height=5, bg=BG, fg=FG, insertbackground=ACC, relief="flat", wrap="word",
                              font=(FONT_L, 11), padx=14, pady=12, highlightthickness=1,
                              highlightbackground=LINE, highlightcolor=ACC)
        self.prompt.pack(fill="x", padx=pad)

        row = tk.Frame(self, bg=BG)
        row.pack(fill="x", padx=pad, pady=(18, 0))
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("W.TCombobox", fieldbackground=BG, background=BG, foreground=FG, bordercolor=LINE,
                     lightcolor=LINE, darkcolor=LINE, arrowcolor=DIM, insertcolor=FG, padding=6)
        st.map("W.TCombobox", fieldbackground=[("readonly", BG)], foreground=[("readonly", FG)])
        for k, v in (("background", BG), ("foreground", FG), ("selectBackground", LINE), ("selectForeground", ACC)):
            self.option_add(f"*TCombobox*Listbox.{k}", v)
        ttk.Combobox(row, textvariable=self.model, values=MODELS, style="W.TCombobox", width=36,
                     font=(FONT_L, 9)).pack(side="left")
        self.stop_b = Btn(row, "stop", self.stop)
        self.stop_b.pack(side="right")
        self.run_b = Btn(row, "run", self.run, True)
        self.run_b.pack(side="right", padx=(0, 10))
        self.stop_b.enable(False)

        label(self, "log", 9).pack(fill="x", padx=pad, pady=(30, 6))
        self.logbox = tk.Text(self, bg=BG, fg="#9aa0a8", relief="flat", wrap="word", font=(MONO, 9), padx=14,
                              pady=10, highlightthickness=1, highlightbackground=LINE, insertbackground=BG,
                              state="disabled")
        self.logbox.pack(fill="both", expand=True, padx=pad)

        foot = tk.Frame(self, bg=BG)
        foot.pack(fill="x", padx=pad, pady=(22, 28))
        self.u = {}
        for k in ("model", "runs", "last run", "total"):
            c = tk.Frame(foot, bg=BG)
            c.pack(side="left", expand=True, fill="x", anchor="w")
            label(c, k, 8).pack(fill="x")
            self.u[k] = label(c, "–", 10, FG, FONT_L)
            self.u[k].pack(fill="x")
        self._usage()

    def _usage(self):
        self.u["model"].config(text=self.model.get().split("/")[-1][:22])
        self.u["runs"].config(text=f"{self.session_runs} now · {self.totals['runs']} all")
        self.u["last run"].config(text="–" if self.last_cost is None else f"${self.last_cost:.4f}")
        self.u["total"].config(text=f"${self.totals['cost']:.4f}")

    def log(self, s):
        self.logbox.config(state="normal")
        self.logbox.insert("end", s)
        self.logbox.see("end")
        self.logbox.config(state="disabled")

    def open_settings(self):
        if self.proc:
            return
        if Setup(self, False).ok:
            self._load_cfg()
            self.log("settings saved.\n")

    def open_history(self):
        win = tk.Toplevel(self)
        win.title("wu · history")
        win.configure(bg=BG)
        win.geometry("640x420")
        try:
            win.iconbitmap(asset("star.ico"))
        except Exception:
            pass
        label(win, "double-click a run to load its task and result", 9).pack(fill="x", padx=30, pady=(24, 8))
        lb = tk.Listbox(win, bg=BG, fg=FG, relief="flat", font=(FONT_L, 10), selectbackground=LINE,
                        selectforeground=ACC, highlightthickness=1, highlightbackground=LINE, activestyle="none")
        lb.pack(fill="both", expand=True, padx=30, pady=(0, 28))
        rows = []

        def fill():
            try:
                rows.extend(self.store.recent())
            except Exception as e:
                rows.append({"started_at": "", "status": "error", "prompt": str(e), "result": ""})
            for r in rows:
                p = (r["prompt"] or "").replace("\n", " ")[:60]
                lb.insert("end", f"{str(r['started_at'])[:16]}   {r['status']:<8}  {p}")
        fill()

        def load(_):
            if lb.curselection():
                r = rows[lb.curselection()[0]]
                self.prompt.delete("1.0", "end")
                self.prompt.insert("1.0", r["prompt"] or "")
                self.log(f"\n— loaded run {r.get('id', '')} ({r['status']})\n{(r['result'] or r.get('error') or '')[:800]}\n")
                win.destroy()
        lb.bind("<Double-Button-1>", load)

    # ---------- data ----------
    def _load_totals(self):
        try:
            n, s = self.store.totals()
            self.totals = {"runs": n, "cost": s}
            self.q.put(("usage", None))
        except Exception as e:
            self.q.put(("log", f"storage: {e}\n"))

    # ---------- run ----------
    def run(self):
        task = self.prompt.get("1.0", "end").strip()
        if not task or self.proc:
            return
        model = self.model.get().strip()
        self.settings["model"] = model
        config.save_settings(self.settings)
        self.stopped = False
        self.run_b.enable(False)
        self.stop_b.enable(True)
        self.status.config(text="running", fg=ACC)
        self.log(f"\n— {time.strftime('%H:%M:%S')} · {model}\n")
        threading.Thread(target=self._worker, args=(task, model), daemon=True).start()

    def _worker(self, task, model):
        key = self.sec["openrouter_api_key"]
        t0, before = time.time(), or_usage(key)
        tf = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
        tf.write(task)
        tf.close()
        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", OPENROUTER_API_KEY=key)
        result = {"ok": False, "content": "", "error": None}
        try:
            self.proc = subprocess.Popen(runner_cmd(model, tf.name), stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, env=env, creationflags=NOWIN, text=True,
                                         encoding="utf-8", errors="replace")
            for line in self.proc.stdout:
                line = ANSI.sub("", line)
                if line.startswith("__RESULT__"):
                    try:
                        result = json.loads(line[10:])
                    except Exception:
                        pass
                elif "fuzzywuzzy" in line or "SequenceMatcher" in line:
                    continue  # harmless warning
                else:
                    self.q.put(("log", line))
            self.proc.wait()
        except Exception as e:
            result["error"] = str(e)
        finally:
            self.proc = None
            os.unlink(tf.name)
        dur = time.time() - t0
        status = "stopped" if self.stopped else ("done" if result["ok"] else "failed")
        if status == "failed" and not result["error"]:
            result["error"] = "The agent process ended without a result (see the log above)."
        time.sleep(2)  # let OpenRouter usage settle
        after = or_usage(key)
        cost = round(after - before, 6) if before is not None and after is not None else None
        self.q.put(("log", f"\n{status} · {dur:.0f}s · " + (f"${cost:.4f}" if cost is not None else "cost n/a")
                    + (f"\n{result['content'][:600]}\n" if result["content"] else "\n")
                    + (f"error: {result['error'][:1500]}\n" if result["error"] else "")))
        try:
            self.store.save(task, model, status, cost, round(dur, 1), result["content"], result["error"],
                            socket.gethostname())
        except Exception as e:
            self.q.put(("log", f"could not save run: {e}\n"))
        self.q.put(("done", (status, cost)))

    def stop(self):
        if self.proc:
            self.stopped = True
            subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"], creationflags=NOWIN,
                           capture_output=True)

    def _pump(self):
        try:
            while True:
                k, v = self.q.get_nowait()
                if k == "log":
                    self.log(v)
                elif k == "usage":
                    self._usage()
                elif k == "done":
                    status, cost = v
                    self.session_runs += 1
                    self.totals["runs"] += 1
                    if cost is not None:
                        self.last_cost = cost
                        self.totals["cost"] += cost
                    self.status.config(text=status, fg=DIM)
                    self.run_b.enable(True)
                    self.stop_b.enable(False)
                    self._usage()
        except queue.Empty:
            pass
        self.u["model"].config(text=self.model.get().split("/")[-1][:22])
        self.after(100, self._pump)


def main():
    app = App()
    if app.ok:
        app.mainloop()


if __name__ == "__main__":
    main()
