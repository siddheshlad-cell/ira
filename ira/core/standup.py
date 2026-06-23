"""Auto daily standup: git commits + work_log + done tasks + mood → Hinglish summary."""
from __future__ import annotations

from . import llm, mood, projects, tasks, translit
from .db import get_conn


def _work_logs_today() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT w.summary, p.name AS project FROM work_log w "
            "LEFT JOIN projects p ON p.id=w.project_id WHERE date(w.ts)=date('now')"
        ).fetchall()
    return [dict(r) for r in rows]


def gather() -> dict:
    """Collect today's raw activity across projects."""
    projects.sync_worklog()  # capture newest commits into work_log first
    commits = {}
    for p in projects.list_all():
        if p.get("path"):
            c = projects.commits_today(p["path"])
            if c:
                commits[p["name"]] = c
    return {
        "commits": commits,
        "work_logs": _work_logs_today(),
        "done": tasks.done_today(),
        "open": tasks.list_open(),
        "mood": mood.latest(),
    }


def generate() -> tuple[dict, str]:
    """Return (raw_data, Hinglish standup text)."""
    d = gather()
    lines = []
    for proj, cs in d["commits"].items():
        lines.append(f"{proj} commits:\n  " + "\n  ".join(cs))
    if d["work_logs"]:
        lines.append("work notes:\n  " + "\n  ".join(
            f"[{w['project'] or '-'}] {w['summary']}" for w in d["work_logs"]))
    if d["done"]:
        lines.append("done tasks:\n  " + "\n  ".join(
            f"{t['title']}" for t in d["done"]))
    open_list = "\n  ".join(
        f"({t['priority']}) {t['title']}" for t in d["open"][:8]) or "koi nahi"
    mood_str = (f"{', '.join(d['mood']['emotions'])} (mood {d['mood']['score']}/10, "
                f"energy {d['mood']['energy']}/10)") if d["mood"] else "unknown"

    raw = "\n".join(lines) if lines else "aaj koi tracked activity nahi."
    prompt = f"""BHASHA RULE (sabse important): jawab ROMAN-SCRIPT HINGLISH me likh \
(Latin letters me Hindi), casual rozmarra. Devanagari ka ek bhi akshar nahi, \
shudh/formal Hindi nahi. Technical terms English me (commit, repo, voice). Koi \
preamble/heading nahi jaise "Here's a standup" — seedha shuru kar.

Aaj ka activity:
{raw}

Pending tasks:
  {open_list}

Siddhesh ka current mood: {mood_str}.

Ek crisp daily standup likh:
1. **Aaj kya hua** — 2-4 bullets.
2. **Kal/aage** — top 2-3 next steps. Agar mood low/energy kam hai to light tasks
   pehle suggest kar, heavy kaam baad me.
Short, motivating par realistic. Data ke bahar kuch invent mat kar."""
    text = llm.chat([{"role": "user", "content": prompt}], fast=False,
                    options={"temperature": 0.5})
    return d, translit.to_roman(text)
