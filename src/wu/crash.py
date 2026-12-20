"""Startup safety net: any crash is written to %APPDATA%\\wu\\crash.log and shown in a message box."""
import sys, time, traceback, threading
from . import config


def report(where="startup"):
    tb = traceback.format_exc()
    try:
        config.APPDIR.mkdir(parents=True, exist_ok=True)
        with open(config.APPDIR / "crash.log", "a", encoding="utf-8") as f:
            f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} {where} ===\n{tb}")
    except Exception:
        pass
    msg = f"wu hit an error ({where}).\n\n{tb.strip().splitlines()[-1]}\n\nDetails: {config.APPDIR / 'crash.log'}"
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, msg, "wu", 0x10)
    except Exception:
        print(msg, file=sys.stderr)


def run(fn):
    threading.excepthook = lambda a: (sys.excepthook(a.exc_type, a.exc_value, a.exc_traceback))
    sys.excepthook = lambda t, v, tb: _hook(t, v, tb)
    try:
        fn()
    except SystemExit:
        raise
    except BaseException:
        report()
        sys.exit(1)


def _hook(t, v, tb):
    try:
        config.APPDIR.mkdir(parents=True, exist_ok=True)
        with open(config.APPDIR / "crash.log", "a", encoding="utf-8") as f:
            f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} uncaught ===\n")
            traceback.print_exception(t, v, tb, file=f)
    except Exception:
        pass


def gui():
    """Entry point for the window (and, with --run, for the agent child process)."""
    import multiprocessing
    multiprocessing.freeze_support()
    def go():
        if len(sys.argv) > 1 and sys.argv[1] == "--selfcheck":  # used by the build script
            from .runner import selfcheck
            sys.exit(selfcheck(sys.argv[2] if len(sys.argv) > 2 else None))
        if len(sys.argv) > 1 and sys.argv[1] == "--run":  # agent child process (see runner.py)
            from .runner import main as run_agent
            sys.exit(run_agent(sys.argv[2:]))
        from .app import main
        main()
    run(go)
