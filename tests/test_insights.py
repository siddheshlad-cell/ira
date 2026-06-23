"""insights.project_mood blending (task mood-at-create + daily mood on work days)."""
from ira.core import insights, projects
from ira.core.db import get_conn


def _seed():
    projects.add("alpha")
    projects.add("beta")
    a = projects.get("alpha")["id"]
    b = projects.get("beta")["id"]
    with get_conn() as conn:
        # alpha: two tasks created at mood 2 and 4
        for s in (2, 4):
            conn.execute(
                "INSERT INTO tasks(project_id,title,priority,mood_at_create,ts) "
                "VALUES(?,?,?,?,datetime('now'))", (a, "t", "med", s))
        # alpha: worked on 2026-06-01, daily mood that day = 6
        conn.execute(
            "INSERT INTO work_log(project_id,summary,ts) VALUES(?,?,?)",
            (a, "w", "2026-06-01T10:00:00"))
        conn.execute(
            "INSERT INTO moods(entry_id,score,emotions,energy,ts) "
            "VALUES(NULL,6,'[]',6,'2026-06-01T11:00:00')")
        # beta: one task at mood 8 (thin)
        conn.execute(
            "INSERT INTO tasks(project_id,title,priority,mood_at_create,ts) "
            "VALUES(?,?,?,?,datetime('now'))", (b, "t", "med", 8))


def test_project_mood_blend_and_rank():
    _seed()
    rows = insights.project_mood()
    by = {r["project"]: r for r in rows}

    # alpha blends [2, 4, 6] -> 4.0 over 3 samples (not thin)
    assert by["alpha"]["avg_mood"] == 4.0
    assert by["alpha"]["n"] == 3
    assert by["alpha"]["thin"] is False

    # beta has a single sample -> thin
    assert by["beta"]["avg_mood"] == 8.0
    assert by["beta"]["thin"] is True

    # ranked low -> high
    assert [r["project"] for r in rows] == ["alpha", "beta"]


def test_no_data_returns_empty():
    assert insights.project_mood() == []
