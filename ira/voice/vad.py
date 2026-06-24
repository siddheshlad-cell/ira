"""Silero-VAD via onnxruntime — ML speech detection without torch (~2MB model).

Energy/RMS VAD can't tell whispered speech from noise (both low energy). Silero
is trained on speech, so it flags soft/whispered audio far better. Used as an
opt-in (mic-cal sets use_silero) post-capture gate: reject noise-only clips so
Whisper isn't fed garbage. Falls back silently to RMS if anything is missing.
"""
from __future__ import annotations

import numpy as np

from ..core.config import CACHE_DIR

MODEL_PATH = CACHE_DIR / "silero_vad.onnx"
MODEL_URL = ("https://raw.githubusercontent.com/snakers4/silero-vad/master/"
             "src/silero_vad/data/silero_vad.onnx")
FRAME = 512  # silero v5 expects 512 samples per step at 16 kHz

_session = None
_state: np.ndarray | None = None


def available() -> bool:
    if not MODEL_PATH.exists():
        return False
    try:
        import onnxruntime  # noqa: F401
        return True
    except Exception:
        return False


def download() -> bool:
    import urllib.request

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        return True
    except Exception:
        return False


def _get_session():
    global _session
    if _session is None:
        import onnxruntime as ort

        so = ort.SessionOptions()
        so.intra_op_num_threads = 1
        so.inter_op_num_threads = 1
        _session = ort.InferenceSession(
            str(MODEL_PATH), sess_options=so,
            providers=["CPUExecutionProvider"])
    return _session


def reset() -> None:
    global _state
    _state = np.zeros((2, 1, 128), dtype=np.float32)


def speech_prob(frame: np.ndarray) -> float:
    """Speech probability for one 512-sample 16k frame (pads/trims to size)."""
    global _state
    if _state is None:
        reset()
    f = frame.astype(np.float32)
    if f.size < FRAME:
        f = np.pad(f, (0, FRAME - f.size))
    elif f.size > FRAME:
        f = f[:FRAME]
    out, _state = _get_session().run(
        None, {"input": f.reshape(1, -1), "state": _state,
               "sr": np.array(16000, dtype=np.int64)})
    return float(out[0][0])


def has_speech(audio_16k: np.ndarray, threshold: float = 0.5) -> bool:
    """True if any 512-frame in the clip clears the speech-probability threshold."""
    reset()
    n = audio_16k.size
    if n == 0:
        return False
    for i in range(0, n - FRAME + 1, FRAME):
        if speech_prob(audio_16k[i:i + FRAME]) >= threshold:
            return True
    return False
