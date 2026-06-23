"""Devanagari -> casual Roman-Hinglish backstop.

Ira's LLM and Whisper STT are *told* to stay in Latin-script Hinglish, but both
slip into Devanagari sometimes. This is the deterministic safety net that runs on
the output boundary: any Devanagari run gets romanised into casual Hinglish
(``yaar``, ``kamal``, ``hoon``, ``mein``) — Latin text, code, and paths are left
untouched. Offline, dependency-light, no model calls.

``to_roman`` is intentionally not a scholarly transliterator — it favours how
Siddhesh actually types Hinglish over phonetic exactness.
"""
from __future__ import annotations

import re

# Devanagari Unicode block (incl. the danda punctuation we normalise away).
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
# Contiguous run of Devanagari + the spaces/marks that bind a word together.
_DEV_RUN = re.compile(r"[ऀ-ॿ]+(?:\s+[ऀ-ॿ]+)*")


def has_devanagari(text: str) -> bool:
    """True if any Devanagari codepoint is present."""
    return bool(_DEVANAGARI.search(text))


# --- casual cleanup over the optitrans scheme --------------------------------
# optitrans gives e.g. "kyA hAla hai", "kamala", "maiM", "hU.N". These passes turn
# that into "kya haal hai", "kamal", "main", "hoon". Order matters.

# 1. unify every nasal marker (anusvara/chandrabindu) to a single "M".
_NASAL = [(".N", "M"), (".n", "M"), ("~", "M")]

# 2. vowel + nasal -> natural Hinglish nasal ending. Longest keys first.
_VOWEL_NASAL = [
    ("aiM", "ain"), ("auM", "aun"), ("AM", "aan"), ("IM", "een"),
    ("UM", "oon"), ("eM", "ein"), ("oM", "on"), ("aM", "an"),
    ("iM", "in"), ("uM", "un"),
]

# 3. long vowels -> doubled Latin (applied mid-word, after the trailing passes).
_VOWELS = [("A", "aa"), ("I", "ee"), ("U", "oo")]

# trailing inherent schwa after a consonant: "kamala" -> "kamal", "yAra" -> "yAr".
# Runs on the *scheme* text while short 'a' and long 'A' are still distinct.
_SCHWA = re.compile(r"(?<=[bcdfghjklmnpqrstvyz])a\b")
# word-final long vowels read shorter in casual Hinglish: "kyA"->"kya", "devanAgarI"->"devanagari".
_TRAIL_LONG = [("A", "a"), ("I", "i"), ("U", "u")]

# 4. consonant casing from the scheme (retroflex/aspirate/sibilant) -> lowercase
#    Hinglish. Longest keys first so digraphs win before single letters.
_CONS = [
    ("Ch", "chh"), ("Th", "th"), ("Dh", "dh"), ("Sh", "sh"),
    ("C", "ch"), ("T", "t"), ("D", "d"), ("N", "n"),
    ("S", "sh"), ("G", "ng"), ("J", "ny"), (".h", ""),
]


def _casual(scheme_text: str) -> str:
    s = scheme_text
    for a, b in _NASAL:
        s = s.replace(a, b)
    for a, b in _VOWEL_NASAL:
        s = s.replace(a, b)
    # drop inherent trailing schwa, then shorten word-final long vowels — both
    # before A/I/U get expanded, so "kamala"->"kamal" and "kyA"->"kya".
    s = _SCHWA.sub("", s)
    for a, b in _TRAIL_LONG:
        s = re.sub(a + r"\b", b, s)
    for a, b in _VOWELS:
        s = s.replace(a, b)
    for a, b in _CONS:
        s = s.replace(a, b)
    return s.lower()


def _romanise_run(dev: str) -> str:
    from indic_transliteration import sanscript
    from indic_transliteration.sanscript import transliterate

    scheme = transliterate(dev, sanscript.DEVANAGARI, sanscript.OPTITRANS)
    return _casual(scheme)


def to_roman(text: str) -> str:
    """Romanise Devanagari runs into casual Hinglish; leave everything else as-is.

    No-op (and no import cost) when the text is already Latin-only — the common
    case, since the models mostly comply.
    """
    if not text or not has_devanagari(text):
        return text
    # normalise danda punctuation that survives as Devanagari.
    text = text.replace("।", ".").replace("॥", ".")
    return _DEV_RUN.sub(lambda m: _romanise_run(m.group(0)), text)


def roman_stream(tokens):
    """Romanise a token stream on whitespace boundaries, preserving live output.

    Buffers each in-progress word so a Devanagari run is never romanised
    half-formed (matras can arrive across tokens), then flushes romanised text as
    soon as whitespace lands. Pure-Latin streams pass through essentially as-is.
    """
    buf = ""
    for tok in tokens:
        buf += tok
        # flush everything up to and including the last whitespace; keep the tail.
        cut = max(buf.rfind(" "), buf.rfind("\n"), buf.rfind("\t"))
        if cut >= 0:
            yield to_roman(buf[: cut + 1])
            buf = buf[cut + 1 :]
    if buf:
        yield to_roman(buf)
