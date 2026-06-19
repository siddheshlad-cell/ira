"""Mic capture. Uses the system default (PipeWire) device so it auto-follows
whatever mic is active — built-in, wired earphones, or Bluetooth headset.

Records at the device's native sample rate, then resamples to 16k for Whisper
(raw ALSA hw devices reject 16k directly → paInvalidSampleRate)."""
from __future__ import annotations

import queue
import sys

import numpy as np

from ..core.config import settings


def _device_rate(device: int | None) -> int:
    import sounddevice as sd

    dev = device if device is not None else sd.default.device[0]
    try:
        return int(sd.query_devices(dev, "input")["default_samplerate"])
    except Exception:
        return 48000  # safe common rate


def _resample_16k(audio: np.ndarray, src_rate: int) -> np.ndarray:
    target = settings.voice.sample_rate
    if src_rate == target or audio.size == 0:
        return audio.astype(np.float32)
    from math import gcd

    import scipy.signal as ss

    g = gcd(src_rate, target)
    return ss.resample_poly(audio, target // g, src_rate // g).astype(np.float32)


def record_until_enter(device: int | None = None) -> np.ndarray:
    """Push-to-talk: record until the user presses Enter. Default device = auto-detect."""
    import sounddevice as sd

    sr = _device_rate(device)
    q: "queue.Queue[np.ndarray]" = queue.Queue()

    def cb(indata, frames, time, status):  # noqa: ANN001
        q.put(indata.copy())

    print("🎙  bol... (Enter dabake rok)", flush=True)
    chunks: list[np.ndarray] = []
    with sd.InputStream(samplerate=sr, channels=1, dtype="float32",
                        device=device, callback=cb):
        sys.stdin.readline()
    while not q.empty():
        chunks.append(q.get())
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return _resample_16k(np.concatenate(chunks, axis=0).flatten(), sr)


def record_seconds(seconds: float, device: int | None = None) -> np.ndarray:
    """Fixed-length capture at the device native rate, resampled to 16k."""
    import sounddevice as sd

    sr = _device_rate(device)
    audio = sd.rec(int(seconds * sr), samplerate=sr, channels=1,
                   dtype="float32", device=device)
    sd.wait()
    return _resample_16k(audio.flatten(), sr)
