"""Mic capture. Push-to-talk = press Enter to start, Enter again to stop."""
from __future__ import annotations

import queue
import sys

import numpy as np

from ..core.config import settings


def record_until_enter() -> np.ndarray:
    """Record mono float32 audio until the user presses Enter. Push-to-talk."""
    import sounddevice as sd

    sr = settings.voice.sample_rate
    q: "queue.Queue[np.ndarray]" = queue.Queue()

    def cb(indata, frames, time, status):  # noqa: ANN001
        q.put(indata.copy())

    print("🎙  bol... (Enter dabake rok)", flush=True)
    chunks: list[np.ndarray] = []
    with sd.InputStream(samplerate=sr, channels=1, dtype="float32", callback=cb):
        # Block on stdin in main thread; audio fills q via callback.
        sys.stdin.readline()
    while not q.empty():
        chunks.append(q.get())
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks, axis=0).flatten()


def record_seconds(seconds: float) -> np.ndarray:
    """Fixed-length capture (used by wake-word follow-up)."""
    import sounddevice as sd

    sr = settings.voice.sample_rate
    audio = sd.rec(int(seconds * sr), samplerate=sr, channels=1, dtype="float32")
    sd.wait()
    return audio.flatten()
