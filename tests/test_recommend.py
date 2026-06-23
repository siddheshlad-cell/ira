"""tasks.recommend mood-aware ordering + due-boost scoring."""
from datetime import date, timedelta

from ira.core import tasks
from ira.core.db import get_conn, now_iso


def _set_mood(score: int, energy: int):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO moods(entry_id, score, emotions, energy, ts) "
            "VALUES(NULL, ?, '[]', ?, ?)",
            (score, energy, now_iso()),
        )


def test_due_boost():
    today = date.today().isoformat()
    soon = (date.today() + timedelta(days=2)).isoformat()
    far = (date.today() + timedelta(days=30)).isoformat()
    assert tasks._due_boost(today) == 2
    assert tasks._due_boost(soon) == 1
    assert tasks._due_boost(far) == 0
    assert tasks._due_boost(None) == 0
    assert tasks._due_boost("not-a-date") == 0


def test_low_energy_front_loads_light_work():
    tasks.add("heavy", priority="high")
    tasks.add("light", priority="low")
    tasks.add("mid", priority="med")
    _set_mood(score=3, energy=3)  # low

    ranked, m, mode = tasks.recommend()
    assert mode == "low"
    assert ranked[0]["priority"] == "low"


def test_high_energy_front_loads_priority():
    tasks.add("heavy", priority="high")
    tasks.add("light", priority="low")
    _set_mood(score=8, energy=8)  # good

    ranked, m, mode = tasks.recommend()
    assert mode == "normal"
    assert ranked[0]["priority"] == "high"


def test_overdue_surfaces_even_when_low():
    tasks.add("light", priority="low")
    tasks.add("urgent", priority="high", due=date.today().isoformat())
    _set_mood(score=2, energy=2)  # low

    ranked, _m, _mode = tasks.recommend()
    # overdue high-priority should win via due-boost despite low energy
    assert ranked[0]["title"] == "urgent"
