"""Wake-word 'Ira' via openWakeWord (optional, voice-pro). Push-to-talk is primary.

A custom 'Ira' model gives best results; until trained, this can run on a
bundled model or be skipped. Import-guarded so the core voice loop never depends on it.
"""
from __future__ import annotations

import numpy as np

from ..core.config import CACHE_DIR, settings

WAKE_DIR = CACHE_DIR / "openwakeword"


def is_available() -> bool:
    try:
        import openwakeword  # noqa: F401

        return True
    except Exception:
        return False


def listen(threshold: float = 0.5) -> bool:
    """Block until the wake word is detected. Returns True on detection.

    Raises RuntimeError if openWakeWord isn't installed (use push-to-talk instead).
    """
    if not is_available():
        raise RuntimeError(
            "openWakeWord nahi mila. `pip install -e '.[voice-pro]'` ya push-to-talk use kar."
        )
    import sounddevice as sd
    from openwakeword.model import Model

    custom = WAKE_DIR / f"{settings.voice.wake_word}.onnx"
    model = Model(wakeword_models=[str(custom)]) if custom.exists() else Model()
    sr = settings.voice.sample_rate
    with sd.InputStream(samplerate=sr, channels=1, dtype="int16") as stream:
        while True:
            frame, _ = stream.read(1280)  # 80ms @16k
            scores = model.predict(np.frombuffer(frame, dtype=np.int16))
            if any(s >= threshold for s in scores.values()):
                return True
