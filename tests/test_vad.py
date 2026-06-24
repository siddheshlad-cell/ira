"""Silero-VAD onnx wrapper — plumbing only (skips if model not downloaded)."""
import numpy as np
import pytest

from ira.voice import vad


@pytest.mark.skipif(not vad.available(), reason="silero model not downloaded")
def test_silence_is_not_speech():
    vad.reset()
    sil = np.zeros(16000, dtype=np.float32)
    assert vad.speech_prob(sil[:vad.FRAME]) < 0.3   # silence → low prob
    assert vad.has_speech(sil) is False


@pytest.mark.skipif(not vad.available(), reason="silero model not downloaded")
def test_frame_padding():
    vad.reset()
    short = np.zeros(100, dtype=np.float32)          # < FRAME, must pad cleanly
    p = vad.speech_prob(short)
    assert 0.0 <= p <= 1.0
