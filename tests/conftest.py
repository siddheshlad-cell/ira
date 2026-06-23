"""Test fixtures: isolate every test on a fresh temp DB (no Ollama needed)."""
from __future__ import annotations

import pytest

from ira.core import db


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    """Point the storage layer at a throwaway sqlite file and init schema."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "ira.db")
    db.init_db()
    yield
