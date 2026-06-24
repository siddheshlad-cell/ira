"""Central config: paths, model names, tunables. No secrets — fully local."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# --- XDG-ish local paths (offline, single-user) ---------------------------
DATA_DIR = Path(os.environ.get("IRA_DATA_DIR", Path.home() / ".local/share/ira"))
CONFIG_DIR = Path(os.environ.get("IRA_CONFIG_DIR", Path.home() / ".config/ira"))
CACHE_DIR = Path(os.environ.get("IRA_CACHE_DIR", Path.home() / ".cache/ira"))

DB_PATH = DATA_DIR / "ira.db"


@dataclass(frozen=True)
class Models:
    # Two-tier brain: deep (text/reflection) vs fast (voice/quick).
    # Low-RAM profile: deep collapsed onto 3b so the 7b (~5GB) never loads.
    deep: str = os.environ.get("IRA_DEEP_MODEL", "qwen2.5:3b-instruct")
    fast: str = os.environ.get("IRA_FAST_MODEL", "qwen2.5:3b-instruct")
    embed: str = "nomic-embed-text"
    embed_dim: int = 768  # nomic-embed-text output dim


@dataclass(frozen=True)
class Voice:
    # faster-whisper size — env-overridable for tight RAM ("tiny" ~75MB for 2GB).
    whisper_model: str = os.environ.get("IRA_WHISPER_MODEL", "base")
    whisper_compute: str = os.environ.get("IRA_WHISPER_COMPUTE", "int8")
    language: str = "hi"              # Hinglish leans hi; whisper auto-detects too
    # Priming prompt biases Whisper to emit Roman-script Hinglish (not Devanagari).
    # Generic mood/work vocab — no rare words (those leak into transcripts).
    stt_prompt: str = (
        "Yaar aaj subah fresh lag raha tha, phir office me kaam zyada ho gaya. "
        "Mood theek hai bas thodi energy kam hai. Kal deadline hai."
    )
    sample_rate: int = 16000
    # noisereduce (light) over-suppresses speech → empty STT. Off by default;
    # enable only with DeepFilterNet (voice-pro) which is gentler.
    denoise: bool = False
    wake_word: str = "ira"
    tts_voice_en: str = "en_US-amy-medium"
    tts_voice_hi: str = "hi_IN-priyamvada-medium"  # Indian female


@dataclass(frozen=True)
class Settings:
    models: Models = field(default_factory=Models)
    voice: Voice = field(default_factory=Voice)
    # Proactive check-in interval (minutes); 0 disables.
    checkin_interval_min: int = 180
    # How many past entries to pull into context via semantic recall.
    recall_k: int = 5
    ollama_host: str = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")


settings = Settings()


def ensure_dirs() -> None:
    for d in (DATA_DIR, CONFIG_DIR, CACHE_DIR):
        d.mkdir(parents=True, exist_ok=True)
