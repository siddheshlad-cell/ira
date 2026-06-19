"""Proactive mood check-ins. One round = Ira asks, user replies, mood logged."""
from __future__ import annotations

from . import llm, mood, tasks
from .db import get_conn, now_iso

# Rotating, low-pressure openers. Index varies so it isn't always the same.
PROMPTS = [
    "Thoda ruk — abhi kaisa feel kar raha hai?",
    "Break le. Mann kaisa hai is waqt?",
    "Ek minute apne liye — kya chal raha hai andar?",
    "Kaisa chal raha hai sab? Energy kaisi hai?",
]


def opener() -> str:
    """Pick an opener (count-based rotation, no randomness needed)."""
    with get_conn() as conn:
        n = conn.execute("SELECT COUNT(*) FROM checkins").fetchone()[0]
    return PROMPTS[n % len(PROMPTS)]


def record(prompt: str, response: str) -> tuple[dict, str]:
    """Store check-in + mood, return (mood, Ira's short reply)."""
    from . import memory

    entry_id = memory.add_entry(response, type="checkin", source="text")
    m = mood.record(entry_id, response)
    with get_conn() as conn:
        mid = conn.execute(
            "SELECT id FROM moods WHERE entry_id=? ORDER BY id DESC LIMIT 1", (entry_id,)
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO checkins(ts, prompt, response, mood_id) VALUES(?,?,?,?)",
            (now_iso(), prompt, response, mid),
        )

    suggestions = tasks.suggest_for_mood(m["score"])
    task_hint = ""
    if suggestions:
        task_hint = "\nPending (mood ke hisaab se): " + "; ".join(
            f"{t['title']}" for t in suggestions)

    reply = llm.chat(
        [{"role": "user", "content":
          f"Siddhesh ne check-in pe kaha: \"{response}\". "
          f"Mood: {', '.join(m['emotions'])} ({m['score']}/10, energy {m['energy']}/10)."
          f"{task_hint}\n"
          f"Ek chhota warm Hinglish reply de (1-2 lines). Agar relevant ho to ek "
          f"halka next step. Pressure mat daal."}],
        fast=True,
    )
    return m, reply
