"""Mood guard: warn before a risky action when mood/energy is low.

Ira is the only layer that has Siddhesh's mood signal, so it can catch
"about to push / power off / release while drained" moments. Pure policy over
the latest mood dict — no model, no I/O. The caller turns a warning into an
extra confirmation; good mood adds zero friction.
"""
from __future__ import annotations

from typing import Optional

# At/below these, a risky action is worth a second look. Matches the "low"
# band used by tasks.recommend (energy<=4 or score<=4).
LOW_ENERGY = 4
LOW_SCORE = 4


def assess(mood: Optional[dict]) -> tuple[bool, str]:
    """Return (warn, reason) for a risky action given the latest mood.

    No mood data → no warning (can't claim what we don't know).
    """
    if not mood:
        return False, ""
    energy = mood.get("energy")
    score = mood.get("score")
    if energy is not None and energy <= LOW_ENERGY:
        return True, f"energy {energy}/10 — kaafi thaka lag raha"
    if score is not None and score <= LOW_SCORE:
        return True, f"mood {score}/10 — abhi low hai"
    return False, ""
