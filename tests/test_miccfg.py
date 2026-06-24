"""Mic calibration math + persistence. Pure — no mic."""
from ira.core import miccfg


def test_threshold_between_floor_and_speech():
    t = miccfg.threshold_from(0.01, 0.05)
    assert 0.01 < t < 0.05


def test_threshold_whisper_speech_near_floor():
    # speech barely above floor (whisper) → still a usable, low threshold
    t = miccfg.threshold_from(0.02, 0.02)
    assert t >= 0.02 and t < 0.05


def test_gain_for_clamps():
    assert miccfg.gain_for(0.08, 0.08) == 1.0          # already at target
    assert miccfg.gain_for(0.004, 0.08) == 20.0        # clamped up
    assert miccfg.gain_for(0.0, 0.08) == 1.0           # silence → no gain


def test_low_confidence():
    assert miccfg.low_confidence(-2.0, 0.1)            # very low logprob
    assert miccfg.low_confidence(-0.2, 0.9)            # high no-speech prob
    assert not miccfg.low_confidence(-0.3, 0.1)        # clear speech


def test_save_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(miccfg, "MIC_PATH", tmp_path / "mic.toml")
    miccfg.save({"threshold": 0.02, "gain_target": 0.1, "device": 3,
                 "use_silero": True})
    cfg = miccfg.load()
    assert cfg["threshold"] == 0.02
    assert cfg["device"] == 3
    assert cfg["use_silero"] is True


def test_load_defaults_when_absent(tmp_path, monkeypatch):
    monkeypatch.setattr(miccfg, "MIC_PATH", tmp_path / "none.toml")
    assert miccfg.load() == miccfg.DEFAULTS
