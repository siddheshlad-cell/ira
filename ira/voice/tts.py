"""Text-to-speech via Piper (offline). Script-routes Hindi vs English voices.

Voice models live in CACHE_DIR/piper as <name>.onnx + <name>.onnx.json.
Download (one-time, online): see `ira voice-setup` hint / README.
"""
from __future__ import annotations

import re
import wave
from pathlib import Path

import numpy as np

from ..core.config import CACHE_DIR, settings

PIPER_DIR = CACHE_DIR / "piper"
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_voices: dict[str, object] = {}


def _voice_path(name: str) -> Path:
    return PIPER_DIR / f"{name}.onnx"


def available(name: str) -> bool:
    return _voice_path(name).exists() and _voice_path(name).with_suffix(".onnx.json").exists()


def _load(name: str):
    if name not in _voices:
        from piper.voice import PiperVoice

        _voices[name] = PiperVoice.load(
            str(_voice_path(name)), str(_voice_path(name).with_suffix(".onnx.json"))
        )
    return _voices[name]


def _pick(text: str) -> str:
    # Devanagari → Hindi voice; otherwise English voice (best for Latin Hinglish).
    return settings.voice.tts_voice_hi if _DEVANAGARI.search(text) else settings.voice.tts_voice_en


def speak(text: str) -> bool:
    """Synthesize and play. Returns False if no voice model is available."""
    if not text.strip():
        return True
    name = _pick(text)
    if not available(name):
        return False
    voice = _load(name)

    import sounddevice as sd

    # synthesize() yields AudioChunk (int16 mono PCM at the voice's sample rate).
    sr = voice.config.sample_rate
    pcm = b"".join(c.audio_int16_bytes for c in voice.synthesize(text))
    audio = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    sd.play(audio, sr)
    sd.wait()
    return True


def to_wav(text: str, out_path: str) -> bool:
    """Render speech to a wav file (no playback). For tests/headless."""
    name = _pick(text)
    if not available(name):
        return False
    voice = _load(name)
    with wave.open(out_path, "wb") as wf:
        voice.synthesize_wav(text, wf)  # sets wav format itself
    return True
