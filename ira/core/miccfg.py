"""Per-user mic calibration for quiet/whispered office speech.

`ira mic-cal` measures the user's ambient floor + soft-speech level and persists
a personalized VAD threshold, input gain, and device to $IRA_CONFIG_DIR/mic.toml.
The capture/STT pipeline reads these so soft speech is detected (no hard floor)
and boosted to a level Whisper can transcribe. Scalar math here is pure + tested.
"""
from __future__ import annotations

from .config import CONFIG_DIR

MIC_PATH = CONFIG_DIR / "mic.toml"

DEFAULTS = {
    "threshold": 0.012,   # VAD speech RMS (was hard-floored at 0.035 — too high)
    "gain_target": 0.08,  # normalize soft speech up to this RMS before STT
    "device": -1,         # input device index; -1 = system default
    "use_silero": False,  # ML VAD (better for whisper) when available
}


def load() -> dict:
    import tomllib

    cfg = dict(DEFAULTS)
    try:
        with MIC_PATH.open("rb") as f:
            cfg.update(tomllib.load(f))
    except (OSError, tomllib.TOMLDecodeError):
        pass
    return cfg


def save(cfg: dict) -> None:
    MIC_PATH.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Ira mic calibration — written by `ira mic-cal`. Edit if needed."]
    for k in ("threshold", "gain_target", "device", "use_silero"):
        v = cfg.get(k, DEFAULTS[k])
        if isinstance(v, bool):
            v = "true" if v else "false"
        elif isinstance(v, str):
            v = f'"{v}"'  # device may be a name like "pipewire" — quote it
        lines.append(f"{k} = {v}")
    MIC_PATH.write_text("\n".join(lines) + "\n")


def threshold_from(floor: float, speech: float) -> float:
    """VAD threshold between ambient floor and measured speech level. Pure.

    Sits 40% of the way from floor to speech so soft speech clears it while
    ambient noise doesn't. Falls back sensibly when speech ≈ floor (whisper).
    """
    if speech <= floor:
        return max(floor * 2.0, 0.008)
    return max(floor + 0.4 * (speech - floor), floor * 1.5, 0.006)


def gain_for(speech_rms: float, target: float) -> float:
    """Input gain to lift measured speech up to target RMS. Clamped [1, 20]."""
    if speech_rms <= 1e-4:
        return 1.0
    return max(1.0, min(target / speech_rms, 20.0))


def low_confidence(avg_logprob: float, no_speech_prob: float) -> bool:
    """Heuristic: was the transcription too uncertain to trust?"""
    return no_speech_prob > 0.6 or avg_logprob < -1.0
