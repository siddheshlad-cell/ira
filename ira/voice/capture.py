"""Mic capture. Uses the system default (PipeWire) device so it auto-follows
whatever mic is active — built-in, wired earphones, or Bluetooth headset.

Records at the device's native sample rate, then resamples to 16k for Whisper
(raw ALSA hw devices reject 16k directly → paInvalidSampleRate)."""
from __future__ import annotations

import queue
import sys

import numpy as np

from ..core import miccfg
from ..core.config import settings


def _resolve_device(device):
    """Explicit arg wins; else the calibrated pin. A string is a device NAME
    (e.g. "pipewire") — stable across PortAudio index reshuffles. -1/None →
    system default; any other int is a (volatile) device index."""
    if device is not None:
        return device
    d = miccfg.load().get("device", -1)
    if isinstance(d, str) and d.strip():
        return d
    return None if d in (-1, None) else int(d)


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

    device = _resolve_device(device)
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


def record_until_silence(
    device: int | None = None,
    max_seconds: float = 15.0,
    silence_sec: float = 1.4,
    start_timeout: float = 8.0,
) -> np.ndarray:
    """Hands-free turn: record until ~1.4s of silence after speech starts.
    No stdin needed → works even when launched as a background task.
    Calibrates the noise floor first so it works in a noisy office. The speech
    threshold comes from `ira mic-cal` (no hard floor) so soft speech registers."""
    import sounddevice as sd

    device = _resolve_device(device)
    cfg_thresh = float(miccfg.load().get("threshold", 0.012))
    sr = _device_rate(device)
    block = max(1, int(0.03 * sr))  # 30 ms frames

    with sd.InputStream(samplerate=sr, channels=1, dtype="float32",
                        device=device, blocksize=block) as stream:
        # Calibrate noise floor (~0.4s of ambient).
        floor_rms = []
        for _ in range(int(0.4 / 0.03)):
            d, _o = stream.read(block)
            floor_rms.append(float(np.sqrt(np.mean(d**2))) if d.size else 0.0)
        # min (not median): a transient noise/word during the short calibration
        # window must not inflate the floor and lock out quiet speech.
        floor = float(np.min(floor_rms)) if floor_rms else 0.0
        # Calibrated personal threshold, but never below live ambient*2 (noise).
        thresh = max(cfg_thresh, floor * 2.0)  # speech must clear this

        import os
        debug = os.environ.get("IRA_VAD_DEBUG")
        if debug:
            print(f"[vad] device={device!r} sr={sr} floor={floor:.4f} "
                  f"cfg_thresh={cfg_thresh} thresh={thresh:.4f}", flush=True)

        print("🎙  bol...", flush=True)
        chunks: list[np.ndarray] = []
        started = False
        silence = 0.0
        elapsed = 0.0
        max_rms = 0.0
        while elapsed < max_seconds:
            d, _o = stream.read(block)
            d = d.flatten()
            chunks.append(d)
            dt = len(d) / sr
            elapsed += dt
            rms = float(np.sqrt(np.mean(d**2))) if d.size else 0.0
            max_rms = max(max_rms, rms)
            if rms > thresh:
                started = True
                silence = 0.0
            elif started:
                silence += dt
                if silence >= silence_sec:
                    break
            elif elapsed >= start_timeout:
                break  # no speech at all
        if debug:
            print(f"[vad] started={started} max_rms={max_rms:.4f} "
                  f"elapsed={elapsed:.1f}s", flush=True)

    if not started or not chunks:
        return np.zeros(0, dtype=np.float32)
    audio = _resample_16k(np.concatenate(chunks).flatten(), sr)
    # Opt-in ML gate: reject noise-only clips (better than RMS for whisper).
    # Any failure (model missing, onnx error) → keep audio (RMS already gated).
    try:
        if miccfg.load().get("use_silero") and audio.size:
            from . import vad
            if vad.available() and not vad.has_speech(audio):
                return np.zeros(0, dtype=np.float32)
    except Exception:
        pass
    return audio


def record_seconds(seconds: float, device: int | None = None) -> np.ndarray:
    """Fixed-length capture at the device native rate, resampled to 16k."""
    import sounddevice as sd

    device = _resolve_device(device)
    sr = _device_rate(device)
    audio = sd.rec(int(seconds * sr), samplerate=sr, channels=1,
                   dtype="float32", device=device)
    sd.wait()
    return _resample_16k(audio.flatten(), sr)
