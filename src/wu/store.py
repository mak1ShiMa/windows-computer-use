"""Run log storage: local SQLite file, or a Neon Postgres database (over its HTTPS SQL endpoint)."""
import json, sqlite3, urllib.request, urllib.parse
from . import config

COLS = "prompt, model, status, cost_usd, duration_s, result, error, machine"
NEON_DDL = ("create table if not exists app_runs (id serial primary key, started_at timestamptz default now(), "
            "prompt text, model text, status text, cost_usd numeric, tokens_in integer, tokens_out integer, "
            "duration_s numeric, steps integer, result text, error text, machine text)")
LOCAL_DDL = ("create table if not exists app_runs (id integer primary key autoincrement, "
             "started_at text default (datetime('now')), prompt text, model text, status text, cost_usd real, "
             "duration_s real, result text, error text, machine text)")


def _http(url, data=None, headers=None, timeout=30):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


class Store:
    def __init__(self, mode, neon_url=None):
        self.mode, self.neon_url = mode, neon_url

    # --- backends ---
    def _neon(self, q, params=()):
        host = urllib.parse.urlparse(self.neon_url).hostname
        body = json.dumps({"query": q, "params": list(params)}).encode()
        return _http(f"https://{host}/sql", body,
                     {"Neon-Connection-String": self.neon_url, "Content-Type": "application/json"})["rows"]

    def _sql(self, q, params=()):
        config.APPDIR.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(config.DB)
        try:
            con.row_factory = sqlite3.Row
            cur = con.execute(q, params)
            rows = [dict(r) for r in cur.fetchall()]
            con.commit()
            return rows
        finally:
            con.close()

    def _run(self, q_pg, q_lite, params=()):
        if self.mode == "neon":
            return self._neon(q_pg, params)
        return self._sql(q_lite, params)

    # --- api ---
    def init(self):
        self._run(NEON_DDL, LOCAL_DDL)

    def save(self, prompt, model, status, cost, dur, result, error, machine):
        p = [prompt, model, status, cost, dur, result, error, machine]
        self._run(f"insert into app_runs({COLS}) values($1,$2,$3,$4,$5,$6,$7,$8)",
                  f"insert into app_runs({COLS}) values(?,?,?,?,?,?,?,?)", p)

    def totals(self):
        r = self._run("select count(*)::int n, coalesce(sum(cost_usd),0)::float s from app_runs",
                      "select count(*) n, coalesce(sum(cost_usd),0) s from app_runs")[0]
        return int(r["n"]), float(r["s"])

    def recent(self, n=30):
        return self._run(
            f"select id, started_at::text started_at, prompt, status, cost_usd::float cost_usd, result, error from app_runs order by id desc limit {int(n)}",
            f"select id, started_at, prompt, status, cost_usd, result, error from app_runs order by id desc limit {int(n)}")
