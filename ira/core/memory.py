"""Entry storage + semantic recall (sqlite-vec KNN over nomic embeddings)."""
from __future__ import annotations

from typing import Optional

import sqlite_vec

from . import llm
from .db import get_conn, now_iso


def add_entry(text: str, type: str = "chat", source: str = "text") -> int:
    """Store an entry and its embedding. Returns entry id."""
    vec = llm.embed(text)
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO entries(ts, type, text, source) VALUES(?,?,?,?)",
            (now_iso(), type, text, source),
        )
        entry_id = cur.lastrowid
        conn.execute(
            "INSERT INTO vec_entries(rowid, embedding) VALUES(?, ?)",
            (entry_id, sqlite_vec.serialize_float32(vec)),
        )
    return entry_id


def recall(query: str, k: int = 5, exclude_id: Optional[int] = None) -> list[dict]:
    """Semantic recall of past entries most relevant to `query`."""
    vec = llm.embed(query)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT e.id, e.ts, e.type, e.text, v.distance
            FROM vec_entries v
            JOIN entries e ON e.id = v.rowid
            WHERE v.embedding MATCH ? AND k = ?
            ORDER BY v.distance
            """,
            (sqlite_vec.serialize_float32(vec), k + (1 if exclude_id else 0)),
        ).fetchall()
    out = [dict(r) for r in rows if r["id"] != exclude_id]
    return out[:k]


def recent(n: int = 10, type: Optional[str] = None) -> list[dict]:
    with get_conn() as conn:
        if type:
            rows = conn.execute(
                "SELECT * FROM entries WHERE type=? ORDER BY ts DESC LIMIT ?",
                (type, n),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM entries ORDER BY ts DESC LIMIT ?", (n,)
            ).fetchall()
    return [dict(r) for r in rows]
