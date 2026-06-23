"""Tasks per project. Captures mood-at-create for mood→work analysis."""
from __future__ import annotations

from typing import Optional

from . import mood as mood_mod
from . import projects
from .db import get_conn, now_iso


def add(title: str, project: Optional[str] = None, priority: str = "med",
        due: Optional[str] = None) -> int:
    pid = None
    if project:
        p = projects.get(project)
        if p:
            pid = p["id"]
    cur_mood = mood_mod.latest()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO tasks(project_id, title, priority, due, mood_at_create, ts) "
            "VALUES(?,?,?,?,?,?)",
            (pid, title, priority, due, cur_mood["score"] if cur_mood else None, now_iso()),
        )
    return cur.lastrowid


def list_open(project: Optional[str] = None) -> list[dict]:
    q = ("SELECT t.*, p.name AS project FROM tasks t "
         "LEFT JOIN projects p ON p.id=t.project_id WHERE t.status!='done'")
    params: list = []
    if project:
        q += " AND p.name=?"
        params.append(project)
    q += " ORDER BY CASE t.priority WHEN 'high' THEN 0 WHEN 'med' THEN 1 ELSE 2 END, t.ts"
    with get_conn() as conn:
        rows = conn.execute(q, params).fetchall()
    return [dict(r) for r in rows]


def done(task_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("UPDATE tasks SET status='done' WHERE id=?", (task_id,))
    return cur.rowcount > 0


def done_today() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT t.title, p.name AS project FROM tasks t "
            "LEFT JOIN projects p ON p.id=t.project_id "
            "WHERE t.status='done' AND date(t.ts)=date('now')"
        ).fetchall()
    return [dict(r) for r in rows]


def suggest_for_mood(score: int, project: Optional[str] = None) -> list[dict]:
    """Mood→work link: low mood → low-priority/light tasks first."""
    tasks = list_open(project)
    if score <= 4:  # low — surface light work
        tasks.sort(key=lambda t: {"low": 0, "med": 1, "high": 2}[t["priority"]])
    return tasks[:3]


_PRIO_W = {"high": 3, "med": 2, "low": 1}


def _due_boost(due: Optional[str]) -> int:
    """+2 if due today/overdue, +1 if within 3 days, else 0. Unparseable → 0."""
    if not due:
        return 0
    from datetime import date

    for fmt in (date.fromisoformat,):
        try:
            d = fmt(due.strip()[:10])
            days = (d - date.today()).days
            if days <= 0:
                return 2
            if days <= 3:
                return 1
            return 0
        except (ValueError, TypeError):
            return 0
    return 0


def recommend(n: int = 3) -> tuple[list[dict], dict, str]:
    """Mood+work-aware "what should I do now".

    Returns (ranked_tasks, mood_or_empty, mode). When energy/mood is low we
    front-load lighter work (overdue items still surface via due-boost);
    otherwise high-priority first. `mode` is 'low' | 'normal' for the reason line.
    """
    open_tasks = list_open()
    m = mood_mod.latest() or {}
    energy = m.get("energy", 6)
    score = m.get("score", 6)
    low = energy <= 4 or score <= 4

    def rank(t: dict) -> tuple:
        p = _PRIO_W[t["priority"]]
        boost = _due_boost(t.get("due"))
        if low:
            # lighter first, but due dates override (boost weighted high)
            return (-(boost * 3 + (4 - p)), t["ts"])
        return (-(p + boost), t["ts"])

    ranked = sorted(open_tasks, key=rank)[:n]
    return ranked, m, ("low" if low else "normal")
