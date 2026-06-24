"""Canned text snippets, typed into the focused window via wtype.

Editable allowlist at $IRA_CONFIG_DIR/snippets.toml (name = "text"). A first run
seeds a few; Siddhesh edits to add his own. Resolution is alias-aware like apps.
"""
from __future__ import annotations

from typing import Optional

from .config import CONFIG_DIR

SNIPPETS_PATH = CONFIG_DIR / "snippets.toml"

_DEFAULTS = {
    "email": "siddheshlad@shreenm.com",
    "signature": "Regards,\\nSiddhesh Lad",
    "commit-footer": "Co-Authored-By: Claude <noreply@anthropic.com>",
}


def _ensure_default() -> None:
    if not SNIPPETS_PATH.exists():
        SNIPPETS_PATH.parent.mkdir(parents=True, exist_ok=True)
        lines = ['# Ira snippets — name = "text". Edit freely.', ""]
        lines += [f'{k} = "{v}"' for k, v in _DEFAULTS.items()]
        SNIPPETS_PATH.write_text("\n".join(lines) + "\n")


def load() -> dict[str, str]:
    import tomllib

    _ensure_default()
    try:
        with SNIPPETS_PATH.open("rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    return {str(k).lower(): str(v) for k, v in data.items() if isinstance(v, str)}


def resolve(name: str, table: Optional[dict[str, str]] = None) -> Optional[str]:
    """Map a spoken snippet name to its text. Exact then substring alias."""
    table = load() if table is None else table
    name = name.strip().lower()
    if not name:
        return None
    if name in table:
        return table[name]
    for alias, text in table.items():
        if alias in name or name in alias:
            return text
    return None
