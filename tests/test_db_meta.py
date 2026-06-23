"""meta_get / meta_set key-value helpers."""
from ira.core import db


def test_meta_roundtrip():
    assert db.meta_get("missing") is None
    db.meta_set("k", "v1")
    assert db.meta_get("k") == "v1"
    db.meta_set("k", "v2")  # upsert overwrites
    assert db.meta_get("k") == "v2"
