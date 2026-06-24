"""Yes/No parsing for voice confirmation. Pure regex — no model, no I/O.

Used to gate `needs_confirm` actions (system power, later L3). Conservative:
only an explicit yes counts as yes; anything unclear is treated as not-yes by
the caller, so a misheard word never confirms a destructive action.
"""
from __future__ import annotations

import re

_YES = re.compile(
    r"\b(haan|han|haa|ha|haanji|ji|yes|yep|yeah|ok|okay|theek|thik|sahi|"
    r"kar do|kar de|karo|confirm|pakka|chalo|chalega|bilkul)\b", re.I)
_NO = re.compile(
    r"\b(nahi|nai|na|mat|ruk|ruko|cancel|rehne de|rehn de|chhod|chod|no|nope|"
    r"abhi nahi|wait|rok)\b", re.I)


def is_yes(text: str) -> bool:
    """True only on an explicit affirmative with no negation present."""
    t = text.strip()
    if not t or _NO.search(t):
        return False
    return bool(_YES.search(t))


def is_no(text: str) -> bool:
    return bool(_NO.search(text.strip()))
