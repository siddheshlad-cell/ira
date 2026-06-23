"""Mood ↔ kaam correlation: which projects track with low/high mood.

Two honest signals, blended per project:
  (a) mood-at-task-create  — how Siddhesh felt when adding that project's tasks
  (b) daily mood on days the project saw work_log activity (commits/notes)
Small samples are surfaced (`n`) so we never overclaim on thin data.
"""
from __future__ import annotations

from .db import get_conn

# Below this many data points a project's mood number is "thin" (low confidence).
THIN_N = 3


def project_mood() -> list[dict]:
    """Per-project mood signal, ranked lowest-mood first.

    Returns [{project, avg_mood, n, thin}] for projects with any signal.
    """
    out: list[dict] = []
    with get_conn() as conn:
        projs = conn.execute(
            "SELECT id, name FROM projects WHERE status='active' ORDER BY name"
        ).fetchall()
        for p in projs:
            scores: list[float] = []

            # (a) mood captured when tasks were created for this project
            for r in conn.execute(
                "SELECT mood_at_create FROM tasks "
                "WHERE project_id=? AND mood_at_create IS NOT NULL",
                (p["id"],),
            ):
                scores.append(float(r[0]))

            # (b) daily avg mood on each day this project had work_log activity
            for d in conn.execute(
                "SELECT DISTINCT date(ts) AS day FROM work_log WHERE project_id=?",
                (p["id"],),
            ):
                r = conn.execute(
                    "SELECT AVG(score) FROM moods WHERE date(ts)=?", (d["day"],)
                ).fetchone()
                if r and r[0] is not None:
                    scores.append(float(r[0]))

            if not scores:
                continue
            n = len(scores)
            out.append({
                "project": p["name"],
                "avg_mood": round(sum(scores) / n, 1),
                "n": n,
                "thin": n < THIN_N,
            })

    out.sort(key=lambda x: x["avg_mood"])
    return out
