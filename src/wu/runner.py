"""Runs one Windows-Use task in its own process, so the app can stop it.

Contract (set by app.py):  wu --run <model> <taskfile> <logfile> <resultfile>
Everything the agent prints, every warning and any traceback goes to <logfile>; the outcome is written
as JSON to <resultfile>. No pipes are used, so it also works from a windowed exe with no console.
"""
import os, sys, json, hashlib, warnings, traceback, logging

# Short extra guidance for the agent, learned from real runs.
HINTS = [
    "To replace text in a text field: click it, press Ctrl+A, press Delete, then type the text once. "
    "Do not rely on a clear-then-type option repeatedly, because it can append instead of replace.",
    "Never repeat the same action more than twice. If it did not work, try a different approach "
    "(a menu instead of a shortcut, a different element, the window title instead of the app name).",
    "If switching to an app by name fails, use its window title or click it in the taskbar.",
    "A PowerShell Shell tool is available. Use it instead of clicking whenever possible: creating folders and "
    "files (for example CSV data), reading or checking files, listing things, running scripts. It is faster and cheaper.",
    "When data has to go into an application, prefer an import feature with a prepared file over typing it by hand.",
]
USAGE = "usage: wu --run <model> <taskfile> <logfile> <resultfile>"


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 4:
        msg = f"{USAGE}\n(this is an internal command; start the app normally)"
        try:
            ctypes_box(msg)
        finally:
            print(msg, file=sys.__stderr__ or sys.stdout or open(os.devnull, "w"))
        return 2
    model, taskfile, logfile, resultfile = argv[:4]
    log = open(logfile, "w", encoding="utf-8", errors="replace", buffering=1)
    sys.stdout = sys.stderr = log
    out = {"ok": False, "content": "", "error": None}
    verbose = os.environ.get("WU_VERBOSE") == "1"
    try:
        os.environ.setdefault("ANONYMIZED_TELEMETRY", "false")
        os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")  # use the bundled price list, no download
        warnings.filterwarnings("ignore", message=".*SequenceMatcher.*")  # harmless fuzzywuzzy notice
        print(f"runner start · python {sys.version.split()[0]} · frozen={getattr(sys, 'frozen', False)} · "
              f"model={model} · key set={bool(os.environ.get('OPENROUTER_API_KEY'))}", flush=True)
        if not os.environ.get("OPENROUTER_API_KEY"):
            raise RuntimeError("OPENROUTER_API_KEY is not set for the runner.")
        task = open(taskfile, encoding="utf-8").read()
        from windows_use.providers.open_router import ChatOpenRouter
        from windows_use import Agent
        quiet_debug(verbose)
        llm = ChatOpenRouter(model=model)
        steps = int(os.environ.get("WU_MAX_STEPS") or 100)
        res = Agent(llm=llm, instructions=HINTS, mode=os.environ.get("WU_MODE") or "normal", use_vision=True,
                    max_steps=steps,
                    max_consecutive_failures=3).invoke(task=task)
        out["content"] = str(getattr(res, "content", None) or res)
        err = getattr(res, "error", None)
        out["error"] = str(err) if err else None
        out["ok"] = bool(getattr(res, "is_done", not err))
        print("\nagent finished", flush=True)
    except BaseException as e:
        tb = traceback.format_exc()
        print("\n" + tb, flush=True)
        out["error"] = f"{type(e).__name__}: {e}"
    finally:
        try:
            with open(resultfile, "w", encoding="utf-8") as f:
                json.dump(out, f)
        finally:
            log.flush()
    return 0 if out["ok"] else 1


class _NoDebug(logging.Filter):
    def filter(self, record):
        return record.levelno > logging.DEBUG


def quiet_debug(verbose):
    """Windows-Use logs every open window title at DEBUG level. Keep that out of logs unless asked for."""
    if verbose:
        return
    for name in list(logging.root.manager.loggerDict):
        if name.startswith("windows_use"):
            lg = logging.getLogger(name)
            if lg.level == logging.NOTSET or lg.level < logging.INFO:
                lg.setLevel(logging.INFO)
    base = logging.getLogger("windows_use")
    base.setLevel(logging.INFO)
    for h in base.handlers + logging.root.handlers:
        h.addFilter(_NoDebug())


def _litellm_dir():
    base = getattr(sys, "_MEIPASS", None)
    if base and os.path.isdir(os.path.join(base, "litellm")):
        return os.path.join(base, "litellm")
    import importlib.util
    spec = importlib.util.find_spec("litellm")
    return list(spec.submodule_search_locations)[0] if spec and spec.submodule_search_locations else None


def selfcheck(outfile=None):
    """Build-time check, run against dist\\ and against an installed copy. Exit code 0 = healthy.
    1) litellm's big JSON data files must parse (a corrupt/truncated copy breaks `import litellm`);
    2) windows_use and the OpenRouter provider must import."""
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    notes = []
    try:
        d = _litellm_dir()
        if d:
            for root, _, files in os.walk(d):
                for fn in files:
                    if fn.endswith(".json") and ("tokenizer" in fn or fn.startswith("model_prices")):
                        path = os.path.join(root, fn)
                        raw = open(path, "rb").read()
                        notes.append(f"{fn}: {len(raw)} bytes sha256={hashlib.sha256(raw).hexdigest()[:16]}")
                        try:
                            json.loads(raw.decode("utf-8"))
                        except Exception as e:
                            raise RuntimeError(f"corrupt data file {path} ({len(raw)} bytes, "
                                               f"sha256={hashlib.sha256(raw).hexdigest()}): {e}")
        import windows_use, windows_use.agent  # noqa: F401
        from windows_use import Agent  # noqa: F401
        from windows_use.providers.open_router import ChatOpenRouter  # noqa: F401
        msg, code = "ok\n" + "\n".join(notes), 0
    except BaseException:
        msg, code = traceback.format_exc() + "\n" + "\n".join(notes), 1
    if outfile:
        with open(outfile, "w", encoding="utf-8") as f:
            f.write(msg)
    return code


def ctypes_box(msg):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, msg, "wu", 0x10)
    except Exception:
        pass


if __name__ == "__main__":
    sys.exit(main())
