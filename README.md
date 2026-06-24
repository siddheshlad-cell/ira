# Ira — offline voice + text personal assistant

Ek **fully offline** personal assistant jo tere **jajbaat (mood)** aur **kaam (dev projects)** dono samajhta hai. Sab kuch local laptop pe — koi cloud nahi.

CPU-only, 16GB RAM ke liye tuned. Voice in + voice out, Hinglish-first.

## Stack (sab local)

- **Brain:** Ollama — `qwen2.5:3b-instruct` (default deep+fast, low-RAM) + `qwen2.5:7b-instruct` (opt-in for weekly review), `nomic-embed-text` (memory)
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
# Companion (jajbaat)
ira chat                 # text chat (mood-tracked, memory-grounded)
ira voice                # push-to-talk voice (Enter to start/stop); --wake for wake-word
ira journal "..."        # freeform journal → mood + reflection
ira mood                 # mood/energy trend graph
ira checkin              # one proactive mood check-in
ira serve                # background check-in scheduler (notify-send)

# Work brain (kaam)
ira project add <name> <path>    # register a git repo
ira dash                 # multi-repo dashboard: dirty · ahead/behind · last commit · stale
ira sync                 # auto-capture new git commits into the work log (idempotent)
ira task add "..." -p <proj> --priority high
ira task list
ira next                 # "ab kya karu" — mood + priority + due aware recommendation
ira standup              # auto daily standup (git + work + mood-aware next steps)
ira insights             # mood ↔ kaam: kis project pe mood low/high rehta hai
ira review [--days 7]    # weekly Hinglish review → saved markdown (uses 7b by default)
ira brief                # morning brief: mood + dash + next + standup, ek jagah
ira do "ab kya karu"     # intent-router: ek command classify + run (mic ke bina test)
```

## Voice intent-router

`ira voice` har utterance ko pehle **route** karta hai: command (`next`, `dash`,
`mood`, `task add ...`, `standup`, `brief`, `journal ...`, `yaad hai ...`, `bas`)
ko uska action chalta hai + bola jaata hai; baaki conversational turn companion
chat me jaata hai. `ira do "..."` se mic ke bina test/use kar.

Classification **fast-path regex** se hoti hai — koi model load nahi. Sirf
fast-path miss pe LLM fallback (set `IRA_ROUTER_LLM=0` to disable). `next`/`dash`/
`mood`/`task`/`insights`/`brief` toh pure SQLite pe chalte hai — Ollama ke bina bhi.

**System control (KDE Wayland, no model):**
- **Dictation** — "dictate" bol → focused window me type (`wtype`); "bas" se nikal.
- **App launch** — "browser kholo" → editable allowlist (`~/.config/ira/apps.toml`).
- **Power** — "lock", "suspend", "reboot", "shutdown", "logout", "<app> band karo".
  Risky actions **voice-confirm** maangte hai (haan/na); reboot/shutdown pe 5s
  cancel-window bhi. `ira do "..."` me typed confirm + Ctrl-C cancel.
- **Mood-guard** — "push kar" jaise risky action pe agar mood/energy low ho
  (Ira ke paas yeh signal hai) → pehle warn + extra confirm. Mood theek ho to
  koi friction nahi. `git push` always confirm (rule 3.3).
- **CRM release ritual** — "release banao 1.3.1" → versionCode `YYMMDDNN` auto +
  versionName/pubspec bump + `flutter build appbundle` (prod) + AAB ko
  `~/Builds/playstore/YYYY/MM/DD/` me file. Confirm + mood-guard (prod ships).
  Dirs: `IRA_CRM_FLUTTER_DIR`, `IRA_BUILDS_DIR`.
- **Auto work-log** — "aaj ka log bana" → din ke git+tasks se professional
  English daily log `~/Logs/prompts/YYYY/MM/DD/HH-MM_*.md` (§10 template).
- **Desktop** — media ("agla gaana"), volume ("awaaz badha"), brightness,
  clipboard read/copy/paste, snippets ("signature daal" → `wtype`), system
  status ("kya chal raha hai"), ollama unload ("ram free kar").
- **Scoped pentest** — "nmap chala bacrm.shreenm.com pe" → **sirf authorized
  CRM-NM targets** (rule 8.2); baaki sab refuse. Output `~/Logs/crm-nm/` me.
  Confirm-gated (noisy). Snippets/apps allowlist: `~/.config/ira/*.toml`.

## Quiet / office speech

Dheere ya whisper bolne ke liye tuned — soft speech ab silently drop nahi hoti:

- **`ira mic-cal`** — teri ambient noise + soft/whisper awaaz measure karke
  per-user VAD threshold + gain set karta hai (`~/.config/ira/mic.toml`). Headset
  pin: `ira mic-cal -d <device>`. ML VAD: `ira mic-cal --silero`.
- **No hard floor + auto-gain** — capture ab calibrated threshold pe trigger hota
  (purana `0.035` floor soft speech ko ignore kar deta tha); STT se pehle audio
  normalize hoti hai. Whisper params bhi faint-speech ke liye loosened.
- **Silero VAD** (opt-in, onnxruntime, ~2MB, no torch) — whisper ko energy-VAD se
  behtar detect karta; noise-only clips reject. RMS fallback hamesha on.
- **Low-confidence feedback** — saaf na suna to Ira "thoda paas/clear bol" bolti
  hai, silently fail nahi hoti.
- **System clean-mic** — `audio/99-ira-clean-mic.conf` PipeWire webrtc
  noise-suppression virtual mic ("ira_clean_mic") banata hai (AC/chatter/keyboard
  har app se pehle hata de, zero install). Apply steps file me. Phir
  `ira mic-cal -d <ira_clean_mic>` se pin kar.

Best results: **wired near-mouth headset** + `ira mic-cal` + clean-mic.

## Data

- DB: `~/.local/share/ira/ira.db`
- Weekly reviews: `~/.local/share/ira/reviews/YYYY-Www.md`
- Piper voices: `~/.cache/ira/piper/`
- Config via env: `IRA_DATA_DIR`, `OLLAMA_HOST`, etc. (see `ira/core/config.py`)

## Low-RAM profile

Defaults are tuned for a 16GB CPU laptop: deep+fast both run `qwen2.5:3b` so the
7B (~5GB) never stays resident. Override per-invocation when you want more depth:

```bash
IRA_DEEP_MODEL=qwen2.5:7b-instruct ira journal "..."   # deeper reflection
IRA_REVIEW_MODEL=qwen2.5:3b-instruct ira review          # lighter weekly review
```

`ira review` already defaults to the 7B (loads only for that call, then unloads).
Pair with the Ollama service env for the full low-RAM setup:
`OLLAMA_KEEP_ALIVE=30s`, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`.

### 2GB profile — `IRA_LOW_RAM=1`

One flag flips the whole stack to fit a ~2GB box: a 1.5B brain, tiny Whisper,
and immediate model unload after every call.

```bash
ollama pull qwen2.5:1.5b-instruct        # one-time (~1GB)
IRA_LOW_RAM=1 ira voice                  # 1.5b + whisper-tiny + keep_alive=0
IRA_LOW_RAM=1 ira chat                   # same, text
```

Measured footprint (this is the whole point — Ira's own process is tiny; the
LLM is the only heavy resident, and `keep_alive=0` frees it the instant a call
ends):

| Mode | Peak RAM |
|---|---|
| Command / voice-command (no LLM) | ~33–250 MB + Ollama idle ~60 MB |
| Text chat / journal (LLM call) | ~1.2 GB |
| Voice chat (whisper-tiny + 1.5b) | ~1.35 GB |

Between LLM calls the model unloads (Ollama drops to ~60 MB), so idle/command
use barely registers. Per-knob overrides still apply: `IRA_DEEP_MODEL`,
`IRA_FAST_MODEL`, `IRA_WHISPER_MODEL`, `IRA_OLLAMA_KEEP_ALIVE`. For a pure
no-LLM command box, add `IRA_ROUTER_LLM=0` (regex routing only).

## Tests

```bash
pip install "pytest>=8.0"
pytest                   # core logic: recommend, insights, sync, meta (no Ollama needed)
```

## Architecture

`ira/core/` is an API-first engine (no CLI coupling) — `ira/cli/` is just one front-end.
Future web/desktop/mobile wrap the same `core/` (planned FastAPI layer).

```
core/  config db llm memory mood journal projects tasks standup checkin
       assistant insights review translit
voice/ capture denoise stt tts wakeword loop
cli/   main ui
scheduler.py
```

## Notes / known tuning areas

- When the LLM or Whisper STT slips into Devanagari, `core/translit.py` romanises it
  to casual Roman-Hinglish on the output boundary (deterministic, offline). Voice
  replies keep Devanagari on purpose — the Hindi Piper voice speaks it better.
- Hinglish-Latin phrasing from the LLM is still rough — prompt tuning ongoing.
- Wake-word "Ira" is short → push-to-talk is primary; train a custom openWakeWord model for best results.
- 7B on CPU ≈ 4-6 tok/s; voice mode uses 3B for snappier replies.
