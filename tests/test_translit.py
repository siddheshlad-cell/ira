"""Devanagari -> casual Roman-Hinglish backstop. Pure function, no Ollama."""
from __future__ import annotations

import pytest

from ira.core import translit


def test_has_devanagari():
    assert translit.has_devanagari("क्या haal hai")
    assert translit.has_devanagari("नमस्ते")
    assert not translit.has_devanagari("kya haal hai")
    assert not translit.has_devanagari("code /home/user x")
    assert not translit.has_devanagari("")


@pytest.mark.parametrize(
    "dev, expected",
    [
        ("नमस्ते", "namaste"),
        ("क्या हाल है", "kya haal hai"),
        ("मैं ठीक हूँ", "main theek hoon"),
        ("कमल", "kamal"),          # trailing inherent schwa dropped
        ("थका हुआ हूँ यार", "thaka hua hoon yaar"),
        ("देवनागरी", "devanaagari"),
        ("कैसा चल रहा है काम", "kaisa chal raha hai kaam"),
    ],
)
def test_to_roman_casual(dev, expected):
    assert translit.to_roman(dev) == expected


def test_latin_is_noop():
    s = "Already roman, push karne ke baad dekh lena."
    assert translit.to_roman(s) is s or translit.to_roman(s) == s
    assert translit.to_roman("") == ""


def test_no_devanagari_survives():
    # whatever the romanisation, output must be pure Latin (no leakage).
    out = translit.to_roman("आज ऑफिस में ब्रेक लिया और प्रोजेक्ट push किया।")
    assert not translit.has_devanagari(out)


def test_mixed_preserves_latin_and_paths():
    out = translit.to_roman("code path /home/user/x.py देख lena")
    assert "/home/user/x.py" in out
    assert not translit.has_devanagari(out)


def test_danda_normalised_to_period():
    out = translit.to_roman("ठीक है।")
    assert "।" not in out
    assert out.endswith(".")


def test_roman_stream_matches_full():
    # streaming token-by-token must equal romanising the whole string.
    full = "मैं ठीक हूँ yaar, kaam chal raha hai"
    tokens = list(full)  # worst case: one char per token (matras split across)
    streamed = "".join(translit.roman_stream(iter(tokens)))
    assert streamed == translit.to_roman(full)
    assert not translit.has_devanagari(streamed)


def test_roman_stream_pure_latin_passthrough():
    toks = ["push ", "karne ", "ke ", "baad"]
    assert "".join(translit.roman_stream(iter(toks))) == "push karne ke baad"
