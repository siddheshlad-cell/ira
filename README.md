# Ira — offline voice + text personal assistant

Ek **fully offline** personal assistant jo tere **jajbaat (mood)** aur **kaam (dev projects)** dono samajhta hai. Sab kuch local laptop pe — koi cloud nahi.

CPU-only, 16GB RAM ke liye tuned. Voice in + voice out, Hinglish-first.

## Stack (sab local)

- **Brain:** Ollama — `qwen2.5:7b-instruct` (deep) + `qwen2.5:3b-instruct` (fast/voice), `nomic-embed-text` (memory)
- **Memory:** SQLite + `sqlite-vec` (semantic recall)
- **Voice:** `faster-whisper` (STT) · `noisereduce` (denoise) · `piper` (TTS) · `openWakeWord` (optional wake-word)
- **UI:** Typer + Rich (calm terminal)

## Setup

```bash
cd ~/Projects/ira
python3 -m venv .venv && . .venv/bin/activate
pip install -e .                 # core (text)
pip install -e '.[voice]'        # + voice (STT/TTS/denoise)
pip install -e '.[voice-pro]'    # + heavy: DeepFilterNet, silero, openWakeWord

ollama pull qwen2.5:7b-instruct && ollama pull qwen2.5:3b-instruct && ollama pull nomic-embed-text
ira init                         # create local db
ira voice-setup                  # one-time: download Piper voices (online)
```

## Use

```bash
ira chat                 # text chat (mood-tracked, memory-grounded)
ira voice                # push-to-talk voice (Enter to start/stop); --wake for wake-word
ira journal "..."        # freeform journal → mood + reflection
ira mood                 # mood/energy trend graph
ira checkin              # one proactive mood check-in
ira serve                # background check-in scheduler (notify-send)

ira project add <name> <path>    # register a git repo
ira project list                 # git-aware status
ira project log <name> "..."     # log work done
ira task add "..." -p <proj> --priority high
ira task list
ira standup              # auto daily standup (git + work + mood-aware next steps)
```

## Data

- DB: `~/.local/share/ira/ira.db`
- Piper voices: `~/.cache/ira/piper/`
- Config via env: `IRA_DATA_DIR`, `OLLAMA_HOST`, etc. (see `ira/core/config.py`)

## Architecture

`ira/core/` is an API-first engine (no CLI coupling) — `ira/cli/` is just one front-end.
Future web/desktop/mobile wrap the same `core/` (planned FastAPI layer).

```
core/  config db llm memory mood journal projects tasks standup checkin assistant
voice/ capture denoise stt tts wakeword loop
cli/   main ui
scheduler.py
```

## Notes / known tuning areas

- Hinglish-Latin phrasing from the LLM is still rough — prompt tuning ongoing.
- STT with `language='hi'` transcribes in Devanagari; Hinglish-Latin output needs work.
- Wake-word "Ira" is short → push-to-talk is primary; train a custom openWakeWord model for best results.
- 7B on CPU ≈ 4-6 tok/s; voice mode uses 3B for snappier replies.
