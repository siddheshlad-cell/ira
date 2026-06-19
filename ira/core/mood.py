"""Mood extraction + trends. LLM rates each entry; stored for trend graphs."""
from __future__ import annotations

import json
from typing import Optional

from . import llm
from .db import get_conn, now_iso

_MOOD_SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "minimum": 1, "maximum": 10},
        "energy": {"type": "integer", "minimum": 1, "maximum": 10},
        "emotions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["score", "energy", "emotions"],
}

_PROMPT = """Niche Siddhesh ki ek baat hai. Uska emotional state aankho.
- score: overall mood 1 (bahut low/sad) se 10 (bahut acha/khush).
- energy: 1 (thaka/drained) se 10 (energetic).
- emotions: 1-3 short emotion words (e.g. ["thaka","frustrated"] ya ["khush","motivated"]).
Sirf JSON de.

Baat: "{text}\""""


def analyze(text: str) -> dict:
    return llm.structured(_PROMPT.format(text=text), _MOOD_SCHEMA, fast=True)


def record(entry_id: int, text: str) -> dict:
    """Analyze + persist mood for an entry. Returns the mood dict."""
    m = analyze(text)
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO moods(entry_id, score, emotions, energy, ts) VALUES(?,?,?,?,?)",
            (entry_id, m["score"], json.dumps(m["emotions"]), m["energy"], now_iso()),
        )
    return m


def latest() -> Optional[dict]:
    with get_conn() as conn:
        r = conn.execute("SELECT * FROM moods ORDER BY ts DESC LIMIT 1").fetchone()
    if not r:
        return None
    d = dict(r)
    d["emotions"] = json.loads(d["emotions"])
    return d


def trends(days: int = 7) -> list[dict]:
    """Daily avg mood/energy over the last `days` days (oldest first)."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT date(ts) AS day,
                   ROUND(AVG(score), 1)  AS avg_score,
                   ROUND(AVG(energy), 1) AS avg_energy,
                   COUNT(*) AS n
            FROM moods
            WHERE ts >= datetime('now', ?)
            GROUP BY day ORDER BY day
            """,
            (f"-{days} days",),
        ).fetchall()
    return [dict(r) for r in rows]
