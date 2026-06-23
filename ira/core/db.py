"""SQLite + sqlite-vec storage. Single local file, no server."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator, Optional

import sqlite_vec

from .config import DB_PATH, ensure_dirs, settings

SCHEMA_VERSION = 1

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);

-- Every utterance/note Ira sees (journal, chat, work log, note).
CREATE TABLE IF NOT EXISTS entries (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    ts     TEXT NOT NULL,                       -- ISO8601 UTC
    type   TEXT NOT NULL CHECK(type IN ('journal','chat','note','work','checkin')),
    text   TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'text' CHECK(source IN ('text','voice'))
);
CREATE INDEX IF NOT EXISTS idx_entries_ts   ON entries(ts);
CREATE INDEX IF NOT EXISTS idx_entries_type ON entries(type);

-- Mood extracted per entry.
CREATE TABLE IF NOT EXISTS moods (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id  INTEGER REFERENCES entries(id) ON DELETE CASCADE,
    score     INTEGER NOT NULL,                 -- 1..10
    emotions  TEXT NOT NULL DEFAULT '[]',       -- JSON array of strings
    energy    INTEGER,                          -- 1..10, nullable
    ts        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_moods_ts ON moods(ts);

CREATE TABLE IF NOT EXISTS projects (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL UNIQUE,
    path    TEXT,                               -- local repo path, nullable
    status  TEXT NOT NULL DEFAULT 'active',
    notes   TEXT NOT NULL DEFAULT '',
    created TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id    INTEGER REFERENCES projects(id) ON DELETE SET NULL,
    title         TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','doing','done')),
    priority      TEXT NOT NULL DEFAULT 'med'  CHECK(priority IN ('low','med','high')),
    due           TEXT,
    mood_at_create INTEGER,
    ts            TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);

CREATE TABLE IF NOT EXISTS work_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    summary    TEXT NOT NULL,
    git_commit TEXT,
    ts         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS checkins (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ts       TEXT NOT NULL,
    prompt   TEXT NOT NULL,
    response TEXT,
    mood_id  INTEGER REFERENCES moods(id) ON DELETE SET NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    ensure_dirs()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def meta_get(key: str) -> Optional[str]:
    with get_conn() as conn:
        r = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return r["value"] if r else None


def meta_set(key: str, value: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )


def init_db() -> None:
    """Create schema + vec table. Idempotent."""
    with get_conn() as conn:
        conn.executescript(_SCHEMA)
        # vec0 virtual table — entry_id -> embedding. Created separately because
        # the dim is a runtime value from config.
        conn.execute(
            f"CREATE VIRTUAL TABLE IF NOT EXISTS vec_entries USING vec0("
            f"embedding float[{settings.models.embed_dim}]);"
        )
        conn.execute(
            "INSERT INTO meta(key, value) VALUES('schema_version', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value;",
            (str(SCHEMA_VERSION),),
        )


def db_status() -> dict:
    """Quick introspection for `ira` health / verification."""
    with get_conn() as conn:
        tables = [
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view') ORDER BY name;"
            )
        ]
        vec_ver = conn.execute("SELECT vec_version();").fetchone()[0]
        ver = conn.execute(
            "SELECT value FROM meta WHERE key='schema_version';"
        ).fetchone()
    return {
        "db_path": str(DB_PATH),
        "schema_version": ver["value"] if ver else None,
        "sqlite_vec": vec_ver,
        "tables": tables,
    }
