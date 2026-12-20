"""Runs one Windows-Use task in its own process, so the app can stop it. Usage: wu-run <model> <taskfile>"""
import os, sys, json, warnings, traceback


def main():
    os.environ.setdefault("ANONYMIZED_TELEMETRY", "false")
    warnings.filterwarnings("ignore", message=".*SequenceMatcher.*")  # harmless fuzzywuzzy notice
    warnings.filterwarnings("ignore", category=UserWarning, module="fuzzywuzzy")
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    model, taskfile = sys.argv[1], sys.argv[2]
    task = open(taskfile, encoding="utf-8").read()
    out = {"ok": False, "content": "", "error": None}
    if not os.environ.get("OPENROUTER_API_KEY"):
        out["error"] = "OPENROUTER_API_KEY is not set for the runner."
        print("\n__RESULT__" + json.dumps(out), flush=True)
        return
    try:
        from windows_use.providers.open_router import ChatOpenRouter
        from windows_use import Agent
        llm = ChatOpenRouter(model=model)  # key comes from OPENROUTER_API_KEY set by the app
        res = Agent(llm=llm, use_vision=True, max_steps=100, max_consecutive_failures=3).invoke(task=task)
        out["content"] = str(getattr(res, "content", None) or res)
        err = getattr(res, "error", None)
        out["error"] = str(err) if err else None
        out["ok"] = bool(getattr(res, "is_done", not err))
    except Exception as e:
        tb = traceback.format_exc()
        print(tb, flush=True)
        out["error"] = f"{type(e).__name__}: {e}\n{tb[-1500:]}"
    print("\n__RESULT__" + json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
