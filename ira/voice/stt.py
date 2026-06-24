"""Speech-to-text via faster-whisper (CTranslate2, CPU int8)."""
from __future__ import annotations

import numpy as np

from ..core import miccfg, translit
from ..core.config import settings

_model = None


def _normalize(audio: np.ndarray) -> np.ndarray:
    """Boost soft speech up to the calibrated target RMS (clamp to avoid clip)."""
    if audio.size == 0:
        return audio
    rms = float(np.sqrt(np.mean(audio ** 2)))
    if rms < 1e-5:
        return audio
    target = float(miccfg.load().get("gain_target", 0.08))
    gain = min(target / rms, 20.0)
    out = audio * gain
    peak = float(np.max(np.abs(out)))
    if peak > 0.99:
        out = out * (0.99 / peak)
    return out.astype(np.float32)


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


def transcribe_conf(audio: np.ndarray) -> tuple[str, dict]:
    """Transcribe to Hinglish text + a confidence dict {avg_logprob, no_speech}.

    Soft speech is normalized first, and the thresholds are loosened so faint
    voiced/whispered audio isn't dropped as 'no speech'."""
    if audio.size == 0:
        return "", {"avg_logprob": 0.0, "no_speech": 1.0}
    audio = _normalize(audio)
    model = _get_model()
    segments, _info = model.transcribe(
        audio,
        language=settings.voice.language,  # 'hi' biases Hinglish; whisper still mixes EN
        vad_filter=True,                   # drop leading/trailing silence
        beam_size=5,                       # better accuracy; clips are short
        initial_prompt=settings.voice.stt_prompt,  # bias Roman-script Hinglish
        no_speech_threshold=0.7,           # less eager to call faint audio silence
        log_prob_threshold=-1.5,           # keep lower-confidence soft speech
        condition_on_previous_text=False,  # short turns; avoid drift
        no_repeat_ngram_size=3,            # kill "aap ki aakor aap ki aakor" loops
        repetition_penalty=1.15,           # discourage repeats on soft audio
    )
    segs = list(segments)
    text = " ".join(s.text.strip() for s in segs).strip()
    if segs:
        conf = {"avg_logprob": sum(s.avg_logprob for s in segs) / len(segs),
                "no_speech": max(s.no_speech_prob for s in segs)}
    else:
        conf = {"avg_logprob": -2.0, "no_speech": 1.0}
    # Whisper transcribes Hindi in Devanagari; Ira keeps text Roman-Hinglish.
    return translit.to_roman(text), conf


def transcribe(audio: np.ndarray) -> str:
    """Transcribe mono float32 16k audio to Hinglish text."""
    return transcribe_conf(audio)[0]
