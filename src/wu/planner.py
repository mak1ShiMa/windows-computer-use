"""Task planner: one cheap model call that splits a big prompt into 3-6 stages."""
import json, re, urllib.request

SYSTEM = (
    "You split a computer task into stages for an AI agent that controls a Windows PC through the GUI and a "
    "PowerShell tool. Return 3 to 6 sequential stages. Each stage must be self-contained and concrete: name the "
    "app, file paths, menus and what 'done' looks like. Prefer PowerShell and file import over clicking and typing "
    "data by hand. Mark a stage \"simple\": true only if it is trivial (open an app, run one command, type a short "
    "text). Reply with ONLY a JSON array like [{\"stage\": \"...\", \"simple\": false}, ...]."
)


def chat(key, model, system, user, timeout=90):
    body = json.dumps({"model": model, "temperature": 0.2, "usage": {"include": True},
                       "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).encode()
    req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=body,
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode())
    cost = (data.get("usage") or {}).get("cost")
    return data["choices"][0]["message"]["content"], (float(cost) if cost is not None else None)


def parse(text):
    """Returns [(stage_text, simple)]. Accepts JSON, or falls back to one stage per non-empty line."""
    m = re.search(r"\[.*\]", text, re.S)
    if m:
        try:
            out = []
            for it in json.loads(m.group(0)):
                if isinstance(it, str):
                    out.append((it.strip(), False))
                elif isinstance(it, dict) and it.get("stage"):
                    out.append((str(it["stage"]).strip(), bool(it.get("simple"))))
            if out:
                return out[:8]
        except Exception:
            pass
    lines = [re.sub(r"^\s*(\d+[.)]|[-*])\s*", "", l).strip() for l in text.splitlines()]
    return [(l, False) for l in lines if l][:8]


def plan(key, model, task):
    """Returns ([(stage, simple)], cost_usd_or_None)."""
    text, cost = chat(key, model, SYSTEM, task)
    return parse(text), cost


CLASSIFY_SYSTEM = (
    "Decide whether a computer task is SIMPLE (one short goal, a few GUI actions, fits one run) or BIG (several "
    "distinct goals or apps, many steps, long data work). Reply with exactly one word: SIMPLE or BIG."
)


def classify(task):
    """Cheap local heuristic: 'simple', 'big' or 'unclear' (then one small model call decides)."""
    t = task.strip()
    n = len(t)
    numbered = len(re.findall(r"(?m)^\s*(\d+[.)]|[-*•])\s+", t))
    lines = len([l for l in t.splitlines() if l.strip()])
    sentences = len(re.findall(r"[.!?](\s|$)", t))
    sequence = len(re.findall(r"\b(then|after that|afterwards|next|finally|and then)\b", t, re.I))
    if numbered >= 3 or n > 600 or lines >= 6 or sequence >= 4:
        return "big"
    if n < 150 and numbered < 2 and sentences <= 2 and sequence <= 1:
        return "simple"
    return "unclear"


def to_text(stages):
    """Editable form: one stage per line, a leading '~ ' marks a simple stage."""
    return "\n".join(("~ " if simple else "") + t.replace("\n", " ") for t, simple in stages)


def from_text(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        simple = line.startswith("~")
        out.append((line.lstrip("~").strip(), simple))
    return out
