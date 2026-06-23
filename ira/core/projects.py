"""Work hub: register local repos, git-aware status, work logging."""
from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Optional

from .db import get_conn, meta_get, meta_set, now_iso

# A repo with no commit in this many days is flagged "stale" in the dashboard.
STALE_DAYS = 14


def _git(path: str, *args: str) -> Optional[str]:
    try:
        out = subprocess.run(
            ["git", "-C", path, *args],
            capture_output=True, text=True, timeout=5,
        )
        return out.stdout.strip() if out.returncode == 0 else None
    except Exception:
        return None


def git_info(path: str) -> Optional[dict]:
    """Branch, last commit, dirty/ahead-behind/age for a local repo. None if not a repo."""
    if not path or not Path(path).exists():
        return None
    branch = _git(path, "rev-parse", "--abbrev-ref", "HEAD")
    if branch is None:
        return None
    last = _git(path, "log", "-1", "--pretty=%h %s")
    commit = _git(path, "rev-parse", "--short", "HEAD")

    porcelain = _git(path, "status", "--porcelain")
    dirty_count = len(porcelain.splitlines()) if porcelain else 0

    # Ahead/behind vs upstream — None when no upstream is configured.
    ahead = behind = None
    ab = _git(path, "rev-list", "--left-right", "--count", "@{u}...HEAD")
    if ab:
        try:
            behind, ahead = (int(x) for x in ab.split())
        except ValueError:
            pass

    # Days since last commit (committer date).
    age_days = None
    ct = _git(path, "log", "-1", "--format=%ct")
    if ct:
        try:
            age_days = int((time.time() - int(ct)) / 86400)
        except ValueError:
            pass

    return {
        "branch": branch,
        "last_commit": last,
        "commit": commit,
        "dirty": dirty_count > 0,
        "dirty_count": dirty_count,
        "ahead": ahead,
        "behind": behind,
        "age_days": age_days,
        "stale": age_days is not None and age_days >= STALE_DAYS,
    }


def commits_today(path: str) -> list[str]:
    out = _git(path, "log", "--since=midnight", "--pretty=%h %s")
    return out.splitlines() if out else []


def add(name: str, path: Optional[str] = None, notes: str = "") -> int:
    if path:
        path = str(Path(path).expanduser().resolve())
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO projects(name, path, notes, created) VALUES(?,?,?,?) "
            "ON CONFLICT(name) DO UPDATE SET path=excluded.path, notes=excluded.notes",
            (name, path, notes, now_iso()),
        )
    return cur.lastrowid


def get(name: str) -> Optional[dict]:
    with get_conn() as conn:
        r = conn.execute("SELECT * FROM projects WHERE name=?", (name,)).fetchone()
    return dict(r) if r else None


def list_all(active_only: bool = True) -> list[dict]:
    q = "SELECT * FROM projects"
    if active_only:
        q += " WHERE status='active'"
    q += " ORDER BY name"
    with get_conn() as conn:
        rows = conn.execute(q).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["git"] = git_info(d["path"]) if d["path"] else None
        out.append(d)
    return out


def log_work(name: str, summary: str) -> int:
    """Record a work-log line for a project (captures current git commit)."""
    proj = get(name)
    if not proj:
        raise ValueError(f"project '{name}' nahi mila. pehle `ira project add`.")
    gi = git_info(proj["path"]) if proj["path"] else None
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO work_log(project_id, summary, git_commit, ts) VALUES(?,?,?,?)",
            (proj["id"], summary, gi["commit"] if gi else None, now_iso()),
        )
    return cur.lastrowid


def sync_worklog() -> dict[str, int]:
    """Auto-capture new git commits across registered repos into work_log.

    Per project we remember the last-synced HEAD in `meta`; on each run only
    commits since then are logged (commit subject + short hash + commit date).
    First sync for a repo baselines from midnight today to avoid dumping all
    history. Returns {project_name: commits_logged} for projects with new work.
    """
    results: dict[str, int] = {}
    for p in list_all():
        path = p.get("path")
        if not path:
            continue
        head = _git(path, "rev-parse", "HEAD")
        if not head:
            continue  # not a repo / empty
        key = f"synced_commit:{p['id']}"
        last = meta_get(key)
        if last:
            out = _git(path, "log", f"{last}..HEAD", "--pretty=%h%x1f%s%x1f%cI")
        else:
            out = _git(path, "log", "--since=midnight", "--pretty=%h%x1f%s%x1f%cI")

        n = 0
        with get_conn() as conn:
            for line in (out.splitlines() if out else []):
                if not line:
                    continue
                short, subj, iso = (line.split("\x1f") + ["", ""])[:3]
                dup = conn.execute(
                    "SELECT 1 FROM work_log WHERE project_id=? AND git_commit=?",
                    (p["id"], short),
                ).fetchone()
                if dup:
                    continue
                conn.execute(
                    "INSERT INTO work_log(project_id, summary, git_commit, ts) "
                    "VALUES(?,?,?,?)",
                    (p["id"], subj, short, iso or now_iso()),
                )
                n += 1
        meta_set(key, head)
        if n:
            results[p["name"]] = n
    return results
