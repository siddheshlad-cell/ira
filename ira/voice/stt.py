"""Speech-to-text via faster-whisper (CTranslate2, CPU int8)."""
from __future__ import annotations

import numpy as np

from ..core import translit
from ..core.config import settings

_model = None


def _get_model():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        _model = WhisperModel(
            settings.voice.whisper_model,
            device="cpu",
            compute_type=settings.voice.whisper_compute,
        )
    return _model


def transcribe(audio: np.ndarray) -> str:
    """Transcribe mono float32 16k audio to Hinglish text."""
    if audio.size == 0:
        return ""
    model = _get_model()
    segments, _info = model.transcribe(
        audio,
        language=settings.voice.language,  # 'hi' biases Hinglish; whisper still mixes EN
        vad_filter=True,                   # drop leading/trailing silence
        beam_size=5,                       # better accuracy; clips are short
        initial_prompt=settings.voice.stt_prompt,  # bias Roman-script Hinglish
    )
    text = " ".join(s.text.strip() for s in segments).strip()
    # Whisper transcribes Hindi in Devanagari; Ira keeps text Roman-Hinglish.
    return translit.to_roman(text)
