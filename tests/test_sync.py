"""projects.sync_worklog: capture new commits into work_log, idempotently."""
import subprocess

from ira.core import projects
from ira.core.db import get_conn


def _git(repo, *args):
    subprocess.run(
        ["git", "-c", "commit.gpgsign=false",
         "-c", "user.email=t@t.t", "-c", "user.name=t", "-C", str(repo), *args],
        check=True, capture_output=True, text=True,
    )


def _commit(repo, name, msg):
    (repo / name).write_text(name)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", msg)


def _worklog_count(pid):
    with get_conn() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM work_log WHERE project_id=?", (pid,)
        ).fetchone()[0]


def test_sync_captures_and_is_idempotent(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _commit(repo, "a.txt", "first commit")
    _commit(repo, "b.txt", "second commit")

    projects.add("r", str(repo))
    pid = projects.get("r")["id"]

    res = projects.sync_worklog()
    assert res.get("r") == 2
    assert _worklog_count(pid) == 2

    # nothing new -> no-op
    assert projects.sync_worklog() == {}
    assert _worklog_count(pid) == 2

    # a new commit gets picked up
    _commit(repo, "c.txt", "third commit")
    assert projects.sync_worklog().get("r") == 1
    assert _worklog_count(pid) == 3
