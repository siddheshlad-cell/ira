"""Work hub: register local repos, git-aware status, work logging."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional

from .db import get_conn, now_iso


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
    """Branch, last commit, dirty flag for a local repo. None if not a repo."""
    if not path or not Path(path).exists():
        return None
    branch = _git(path, "rev-parse", "--abbrev-ref", "HEAD")
    if branch is None:
        return None
    last = _git(path, "log", "-1", "--pretty=%h %s")
    dirty = bool(_git(path, "status", "--porcelain"))
    commit = _git(path, "rev-parse", "--short", "HEAD")
    return {"branch": branch, "last_commit": last, "dirty": dirty, "commit": commit}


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
