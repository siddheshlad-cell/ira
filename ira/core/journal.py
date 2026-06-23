"""Freeform journaling: store entry, extract mood, return a short reflection."""
from __future__ import annotations

from . import llm, memory, mood, translit

_REFLECT = """Siddhesh ne abhi yeh journal kiya:
"{text}"

Detected mood: {emotions} (score {score}/10, energy {energy}/10).

Ek chhota, warm Hinglish reflection de (2-3 lines max). Feeling acknowledge kar,
genuine ho — fake positivity nahi. Agar low lage to ek halka sa step suggest kar."""


def write(text: str, source: str = "text") -> tuple[int, dict, str]:
    """Store journal entry, analyze mood, generate reflection.
    Returns (entry_id, mood, reflection)."""
    entry_id = memory.add_entry(text, type="journal", source=source)
    m = mood.record(entry_id, text)
    reflection = llm.chat(
        [
            {
                "role": "user",
                "content": _REFLECT.format(
                    text=text,
                    emotions=", ".join(m["emotions"]),
                    score=m["score"],
                    energy=m["energy"],
                ),
            }
        ],
        fast=False,
    )
    return entry_id, m, translit.to_roman(reflection)
