"""Type text into the focused window via `wtype` (Wayland virtual keyboard).

Pure subprocess — zero model, works at 2GB. `type_text` sends a string to
whatever window currently has focus; the dictation loop (voice/loop.py) calls it
each turn. Spoken punctuation words map to real characters via `transform`.
"""
from __future__ import annotations

import re
import shutil
import subprocess

# Spoken token -> literal it types. Order-independent (whole-word match).
_PUNCT = {
    "nayi line": "\n", "nai line": "\n", "new line": "\n", "newline": "\n",
    "enter": "\n",
    "comma": ", ", "kama": ", ",
    "full stop": ". ", "fullstop": ". ", "point": ". ", "period": ". ",
    "question mark": "? ", "sawaal": "? ",
    "space": " ",
    "colon": ": ", "semicolon": "; ",
    "open bracket": "(", "close bracket": ")",
    "quote": '"',
}
_PAT = re.compile(r"\b(" + "|".join(re.escape(k) for k in _PUNCT) + r")\b", re.I)


def available() -> bool:
    return shutil.which("wtype") is not None


def transform(text: str) -> str:
    """Replace spoken punctuation words with their characters; tidy spacing."""
    out = _PAT.sub(lambda m: _PUNCT[m.group(1).lower()], text)
    out = re.sub(r" +([,.;:?])", r"\1", out)   # no space before punctuation
    out = re.sub(r"[ \t]+", " ", out)
    return out.strip(" ")


def type_text(text: str) -> bool:
    """Type `text` into the focused window. False if wtype is missing/fails."""
    if not text:
        return True
    if not available():
        return False
    try:
        subprocess.run(["wtype", text], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        return False
    return True
