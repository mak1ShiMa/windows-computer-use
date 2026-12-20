"""Run memory: a small SQLite notebook that carries what happened across the stages and retries of one job.

It does NOT change what Windows-Use remembers inside a single stage (its own per-step context); it feeds a short
summary into the prompt of each later stage and each retry."""
import re, sqlite3, time
from . import config

_FAIL = re.compile(r"fail|error|not found|could not|cannot|unable|denied|invalid", re.I)


def _con():
    config.APPDIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.DB)
    con.execute("create table if not exists run_notes (id integer primary key autoincrement, job text, stage integer, "
                "kind text, text text, ts text default (datetime('now')))")
    return con


def add(job, stage, kind, text):
    con = _con()
    try:
        con.execute("insert into run_notes(job, stage, kind, text) values(?,?,?,?)", (job, stage, kind, text[:1200]))
        con.commit()
    finally:
        con.close()


def failed_actions(log_text, limit=5):
    """Pick '[Tool Call] ... / [Tool Result] ...' pairs from a run log whose result looks like a failure."""
    out, call = [], None
    for line in log_text.splitlines():
        if "Tool Call:" in line:
            call = line.split("Tool Call:", 1)[1].strip()
        elif "Tool Result:" in line and call:
            res = line.split("Tool Result:", 1)[1].strip()
            if _FAIL.search(res):
                out.append(f"{call} -> {res[:120]}")
            call = None
    return out[-limit:]


def summary(job, max_chars=1500):
    con = _con()
    try:
        rows = con.execute("select stage, kind, text from run_notes where job=? order by id", (job,)).fetchall()
    finally:
        con.close()
    lines = []
    for stage, kind, text in rows:
        if kind == "done":
            lines.append(f"- Stage {stage} done: {text[:300]}")
        elif kind == "failed_action":
            lines.append(f"- Stage {stage}, action that failed (avoid repeating): {text}")
        elif kind == "stage_failed":
            lines.append(f"- Stage {stage} did not finish: {text[:300]}")
    s = "\n".join(lines)
    return s[-max_chars:]


def new_job_id():
    return time.strftime("%Y%m%d-%H%M%S")
