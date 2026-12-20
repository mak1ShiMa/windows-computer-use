import os, sys, json, re, time, queue, threading, subprocess, socket, urllib.request
import tkinter as tk
from tkinter import ttk

from . import config, memory, planner, dialogs
from .store import Store
from .setup import Setup
from .ui import BG, FG, DIM, LINE, ACC, FONT, FONT_L, MONO, Btn, label, asset

FAST_MODEL = "deepseek/deepseek-v4.1-flash-1214"
STRONG_MODEL = "anthropic/claude-sonnet-5.5"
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


def runner_cmd(*args):
    if getattr(sys, "frozen", False):
        return [sys.executable, "--run", *args]
    py = re.sub(r"pythonw(\.exe)?$", "python.exe", sys.executable, flags=re.I)
    return [py, "-m", "wu", "--run", *args]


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
        for text, cmd in (("settings", self.open_settings), ("history", self.open_history), ("recipes", self.open_recipes)):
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
        label(row, "steps", 9).pack(side="left", padx=(16, 6))
        self.steps = tk.StringVar(value=str(self.settings.get("max_steps", 100)))
        tk.Entry(row, textvariable=self.steps, width=4, bg=BG, fg=FG, insertbackground=ACC, relief="flat",
                 font=(FONT_L, 10), justify="center", highlightthickness=1, highlightbackground=LINE,
                 highlightcolor=ACC).pack(side="left", ipady=4)
        self.stop_b = Btn(row, "stop", self.stop)
        self.stop_b.pack(side="right")
        self.run_b = Btn(row, "run", self.run, True)
        self.run_b.pack(side="right", padx=(0, 10))
        self.plan_b = Btn(row, "plan", self.plan)
        self.plan_b.pack(side="right", padx=(0, 10))
        self.stop_b.enable(False)

        self.hint = label(self, "", 9)
        self.hint.pack(fill="x", padx=pad, pady=(8, 0))
        self.model.trace_add("write", lambda *a: self._hint())
        self._hint()

        label(self, "log", 9).pack(fill="x", padx=pad, pady=(24, 6))
        self.logbox = tk.Text(self, height=6, bg=BG, fg="#9aa0a8", relief="flat", wrap="word", font=(MONO, 9), padx=14,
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

    def _hint(self):
        m = self.model.get().lower()
        text = ""
        if "haiku" in m:
            text = "haiku: fast and cheap, but may give up on long tasks."
        elif "sonnet" in m or "opus" in m:
            text = "sonnet/opus: stronger for long or fiddly tasks, costs more."
        elif "deepseek" in m:
            text = "deepseek flash: cheapest, best for short, clear tasks."
        self.hint.config(text=text)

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
    def _busy(self, on):
        for b in (self.run_b, self.plan_b):
            b.enable(not on)
        self.stop_b.enable(on)

    def _read_inputs(self):
        task = self.prompt.get("1.0", "end").strip()
        model = self.model.get().strip()
        try:
            steps = max(5, min(300, int(self.steps.get())))
        except ValueError:
            steps = 100
        self.steps.set(str(steps))
        self.settings["model"], self.settings["max_steps"] = model, steps
        config.save_settings(self.settings)
        return task, model, steps

    def open_recipes(self):
        def use(text):
            self.prompt.delete("1.0", "end")
            self.prompt.insert("1.0", text)
        dialogs.recipes_dialog(self, use)

    def run(self):
        """Press run: simple prompts run directly; big ones are split into stages automatically."""
        task, model, steps = self._read_inputs()
        if not task or self.proc:
            return
        if not self.settings.get("auto_plan", True):
            self._start_job([(task, False)], model, steps, staged=False)
            return
        self._busy(True)
        self.stop_b.enable(False)
        self.status.config(text="checking", fg=ACC)
        threading.Thread(target=self._auto, args=(task, model, steps), daemon=True).start()

    def _planner_cost(self, cost, what):
        if not cost:
            return
        pm = self.settings.get("planner_model", FAST_MODEL)
        try:
            self.store.save("[planner] " + what[:80], pm, "plan", cost, 0, "", None, socket.gethostname())
        except Exception:
            pass
        self.q.put(("cost", cost))

    def _auto(self, task, model, steps):
        key, pm = self.sec["openrouter_api_key"], self.settings.get("planner_model", FAST_MODEL)
        try:
            kind = planner.classify(task)
            if kind == "unclear":
                txt, cost = planner.chat(key, pm, planner.CLASSIFY_SYSTEM, task, timeout=40)
                self._planner_cost(cost, "classify")
                kind = "big" if "BIG" in txt.upper() else "simple"
            if kind == "simple":
                self.q.put(("start", ([(task, False)], model, steps, False)))
                return
            self.q.put(("log", "\nbig task: splitting it into stages automatically\n"))
            stages, cost = planner.plan(key, pm, task)
            self._planner_cost(cost, "plan")
            if len(stages) < 2:
                self.q.put(("start", ([(task, False)], model, steps, False)))
            elif self.settings.get("review_plan"):
                self.q.put(("plan", (stages, model, steps)))
            else:
                self.q.put(("log", "plan:\n" + "\n".join(
                    f"  {i}. {'(simple) ' if sm else ''}{t}" for i, (t, sm) in enumerate(stages, 1)) + "\n"))
                self.q.put(("start", (stages, model, steps, True)))
        except Exception as e:
            self.q.put(("log", f"auto-planning failed ({e}); running as one task.\n"))
            self.q.put(("start", ([(task, False)], model, steps, False)))

    def plan(self):
        """Manual: always plan, and always show the plan for editing."""
        task, model, steps = self._read_inputs()
        if not task or self.proc:
            return
        self._busy(True)
        self.stop_b.enable(False)
        self.status.config(text="planning", fg=ACC)
        self.log(f"\n— planning with {self.settings.get('planner_model', FAST_MODEL)}\n")

        def work():
            try:
                stages, cost = planner.plan(self.sec["openrouter_api_key"],
                                            self.settings.get("planner_model", FAST_MODEL), task)
                self._planner_cost(cost, "plan")
                self.q.put(("plan", (stages, model, steps)))
            except Exception as e:
                self.q.put(("log", f"planning failed: {e}\n"))
                self.q.put(("idle", None))
        threading.Thread(target=work, daemon=True).start()

    def _show_plan(self, stages, model, steps):
        self.status.config(text="idle", fg=DIM)
        self._busy(False)
        if not stages:
            self.log("the planner returned no stages.\n")
            return

        def go(text):
            st = planner.from_text(text)
            if st:
                self._start_job(st, model, steps, staged=True)
        dialogs.plan_dialog(self, planner.to_text(stages), go)

    def _start_job(self, stages, model, steps, staged):
        self.stopped = False
        self._busy(True)
        self.status.config(text="running", fg=ACC)
        threading.Thread(target=self._job, args=(stages, model, steps, staged), daemon=True).start()

    def _job(self, stages, model, steps, staged):
        s = self.settings
        fast, strong = s.get("fast_model", FAST_MODEL), s.get("strong_model", STRONG_MODEL)
        max_retries = int(s.get("max_retries", 1)) if staged else 0
        cap = float(s.get("cost_cap", 0.5)) if staged else 0
        job, total, n = memory.new_job_id(), 0.0, len(stages)
        final = "done"
        for i, (text, simple) in enumerate(stages, 1):
            if self.stopped:
                final = "stopped"
                break
            use_model = fast if (simple and staged) else model
            mode = "flash" if (simple and staged) else "normal"
            tag = f"[{i}/{n}] " if staged else ""
            notes = memory.summary(job) if staged else ""
            r = self._exec(self._compose(text, notes), tag + text, use_model, steps, mode, tag, job, i)
            total += r["cost"] or 0
            attempts = 0
            while (r["status"] == "failed" and attempts < max_retries and not self.stopped
                   and (cap <= 0 or total < cap) and strong and strong != use_model):
                attempts += 1
                self._note_failure(job, i, r)
                self.q.put(("log", f"\nstage {i} did not finish — retrying once with {strong} "
                                   f"(spent so far ${total:.4f}, cap ${cap:.2f})\n"))
                retry = "Previous attempt: " + (r["summary"] or "it stalled.")
                r = self._exec(self._compose(text, memory.summary(job), retry), tag + "retry: " + text, strong,
                               steps, "normal", tag, job, i)
                total += r["cost"] or 0
            if r["status"] == "done":
                memory.add(job, i, "done", r["result"].get("content") or "stage finished")
            else:
                self._note_failure(job, i, r)
                final = r["status"]
                if staged:
                    reason = "stopped by you" if final == "stopped" else "failed"
                    self.q.put(("log", f"\nstage {i}/{n} {reason}; remaining stages skipped. "
                                       f"memory notes kept for job {job}.\n"))
                break
        if staged:
            self.q.put(("log", f"\njob {final} · total ${total:.4f}\n"))
        self.q.put(("done", final))

    def _note_failure(self, job, i, r):
        for fa in r["failed_actions"]:
            memory.add(job, i, "failed_action", fa)
        memory.add(job, i, "stage_failed", r["summary"] or "no result")

    def _compose(self, text, notes, retry=None):
        parts = []
        if notes:
            parts.append("Progress so far in this job (earlier stages, for context):\n" + notes)
        parts.append(("Current stage:\n" if notes or retry else "") + text)
        if retry:
            parts.append(retry + " Do not repeat the actions that failed; try a different approach "
                         "(a menu instead of a shortcut, the Shell tool instead of clicking, another element).")
        if notes:
            parts.append("Work only on the current stage and finish when it is done.")
        return "\n\n".join(parts)

    def _exec(self, task, label_text, model, steps, mode, tag, job, stage):
        """Runs one agent process to completion. Returns a dict with status, result, cost, summary, failed_actions."""
        key = self.sec["openrouter_api_key"]
        t0, before = time.time(), or_usage(key)
        runs = config.APPDIR / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        taskfile, logfile, resfile = (runs / f"{stamp}.task.txt", runs / f"{stamp}.log", runs / f"{stamp}.result.json")
        taskfile.write_text(task, encoding="utf-8")
        self.q.put(("log", f"\n— {time.strftime('%H:%M:%S')} · {tag}{model}\n"))
        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", OPENROUTER_API_KEY=key,
                   WU_VERBOSE="1" if self.settings.get("verbose") else "0", WU_MAX_STEPS=str(steps), WU_MODE=mode)
        result, code = {"ok": False, "content": "", "error": None}, None
        try:
            self.proc = subprocess.Popen(runner_cmd(model, str(taskfile), str(logfile), str(resfile)), env=env,
                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, creationflags=NOWIN, cwd=str(runs))
            pos = 0

            def drain():
                nonlocal pos
                try:
                    with open(logfile, "rb") as f:
                        f.seek(pos)
                        data = f.read()
                        pos += len(data)
                    for line in data.decode("utf-8", "replace").splitlines(True):
                        line = ANSI.sub("", line)
                        if "fuzzywuzzy" in line or "SequenceMatcher" in line or not line.strip():
                            continue
                        if not self.settings.get("verbose") and line.startswith("[DEBUG]"):
                            continue
                        self.q.put(("log", line))
                except FileNotFoundError:
                    pass
            while self.proc.poll() is None:
                drain()
                time.sleep(0.4)
            drain()
            code = self.proc.returncode
        except Exception as e:
            result["error"] = f"could not start the agent process: {e}"
        finally:
            self.proc = None
        try:
            result = json.loads(resfile.read_text(encoding="utf-8"))
        except Exception:
            pass
        try:
            full = logfile.read_text(encoding="utf-8", errors="replace")
        except Exception:
            full = ""
        tail = full[-1500:]
        dur = time.time() - t0
        status = "stopped" if self.stopped else ("done" if result["ok"] else "failed")
        if status == "failed" and not result["error"]:
            result["error"] = "The agent process ended without a result."
        summary = (result.get("error") or result.get("content") or "")[:300]
        if status == "failed" and tail:
            result["error"] = f"{result['error']}\n--- log tail ---\n{tail}"
        # OpenRouter's usage counter lags behind the run: poll until it moves (max ~8 s), else report n/a
        after = None
        for _ in range(4):
            time.sleep(2)
            after = or_usage(key)
            if before is not None and after is not None and after > before:
                break
        ok_cost = before is not None and after is not None and after > before
        cost = round(after - before, 6) if ok_cost else None
        self.q.put(("log", f"\n{status} · exit code {code} · {dur:.0f}s · "
                    + (f"${cost:.4f}" if cost is not None else "cost n/a")
                    + f"\nlog file: {logfile}\n"
                    + (f"{result['content'][:600]}\n" if result["content"] else "")
                    + (f"error: {result['error'][:600]}\n" if status == "failed" else "")))
        try:
            self.store.save(label_text, model, status, cost, round(dur, 1), result["content"], result["error"],
                            socket.gethostname())
        except Exception as e:
            self.q.put(("log", f"could not save run: {e}\n"))
        self.q.put(("tally", cost))
        return {"status": status, "result": result, "cost": cost, "summary": summary,
                "failed_actions": memory.failed_actions(full)}

    def stop(self):
        self.stopped = True
        if self.proc:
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
                elif k == "plan":
                    self._show_plan(*v)
                elif k == "start":
                    self._start_job(*v)
                elif k == "cost":
                    self.totals["cost"] += v
                    self._usage()
                elif k == "idle":
                    self.status.config(text="idle", fg=DIM)
                    self._busy(False)
                elif k == "tally":
                    self.session_runs += 1
                    self.totals["runs"] += 1
                    if v is not None:
                        self.last_cost = v
                        self.totals["cost"] += v
                    self._usage()
                elif k == "done":
                    self.status.config(text=v, fg=DIM)
                    self._busy(False)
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
