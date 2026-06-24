"""Ira CLI entrypoint (Typer)."""
from __future__ import annotations

from typing import Optional

import typer

from ..core import db
from . import ui

app = typer.Typer(
    name="ira",
    help="Ira — offline voice + text personal assistant (mood + work brain).",
    no_args_is_help=True,
    add_completion=False,
)


@app.command()
def init() -> None:
    """Create the local database + schema. Idempotent."""
    db.init_db()
    st = db.db_status()
    ui.info(f"db ready → {st['db_path']}")
    ui.info(f"tables: {', '.join(st['tables'])}")


@app.command()
def health() -> None:
    """Show local DB + sqlite-vec status (P0 verification)."""
    db.init_db()
    st = db.db_status()
    ui.banner()
    ui.console.print(f"[muted]db:[/] {st['db_path']}")
    ui.console.print(f"[muted]schema:[/] v{st['schema_version']}")
    ui.console.print(f"[muted]sqlite-vec:[/] {st['sqlite_vec']}")
    ui.console.print(f"[muted]tables:[/] {', '.join(st['tables'])}")


@app.command()
def chat(fast: bool = typer.Option(False, help="Use the fast 3B model.")) -> None:
    """Talk to Ira (text). Stores entries + mood, grounds in memory."""
    from ..core import assistant, llm

    db.init_db()
    if not llm.ping():
        ui.console.print("[bad]Ollama nahi chal raha.[/] `ollama serve` start kar.")
        raise typer.Exit(1)

    ui.banner()
    ui.info("type 'exit' ya Ctrl-C to chhodne ke liye.\n")
    history: list[dict[str, str]] = []
    while True:
        try:
            text = ui.you_prompt().strip()
        except (EOFError, KeyboardInterrupt):
            ui.console.print("\n[muted]phir milte hai.[/]")
            break
        if not text:
            continue
        if text.lower() in {"exit", "quit", "bye"}:
            ui.console.print("[muted]phir milte hai.[/]")
            break
        reply = ui.stream_ira(assistant.respond(history, text, fast=fast))
        history.append({"role": "user", "content": text})
        history.append({"role": "assistant", "content": reply})


@app.command()
def journal(text: Optional[str] = typer.Argument(None, help="Journal text.")) -> None:
    """Write a freeform journal entry; Ira reflects + tracks mood."""
    from ..core import journal as journal_mod
    from ..core import llm

    db.init_db()
    if not llm.ping():
        ui.console.print("[bad]Ollama nahi chal raha.[/] `ollama serve` start kar.")
        raise typer.Exit(1)
    if not text:
        text = ui.console.input("[you]journal › [/]").strip()
    if not text:
        raise typer.Exit()
    _id, m, reflection = journal_mod.write(text)
    ui.mood_line(m)
    ui.ira_say(reflection)


@app.command()
def mood(days: int = typer.Option(7, help="Trend window in days.")) -> None:
    """Show mood + energy trend."""
    from ..core import mood as mood_mod

    db.init_db()
    data = mood_mod.trends(days=days)
    if not data:
        ui.info("abhi koi mood data nahi. `ira journal` ya `ira chat` se shuru kar.")
        raise typer.Exit()
    cur = mood_mod.latest()
    if cur:
        ui.mood_line(cur)
    try:
        import plotext as plt

        plt.clear_figure()
        plt.plot([d["avg_score"] for d in data], marker="braille", label="mood")
        plt.plot([d["avg_energy"] for d in data], marker="braille", label="energy")
        plt.xticks(range(len(data)), [d["day"][5:] for d in data])
        plt.ylim(0, 10)
        plt.title(f"last {days} days")
        plt.theme("clear")
        plt.plotsize(60, 18)
        plt.show()
    except Exception:
        for d in data:
            ui.console.print(
                f"[muted]{d['day']}[/]  mood {d['avg_score']}  energy {d['avg_energy']}"
            )


project_app = typer.Typer(help="Manage dev projects (git-aware work hub).", no_args_is_help=True)
task_app = typer.Typer(help="Tasks per project.", no_args_is_help=True)
app.add_typer(project_app, name="project")
app.add_typer(task_app, name="task")


@project_app.command("add")
def project_add(
    name: str,
    path: Optional[str] = typer.Argument(None, help="Local repo path."),
    notes: str = typer.Option("", help="Short notes."),
) -> None:
    """Register/update a project."""
    from ..core import projects

    db.init_db()
    projects.add(name, path, notes)
    gi = projects.git_info(path) if path else None
    ui.info(f"project '{name}' saved.")
    if gi:
        ui.console.print(
            f"[muted]git:[/] {gi['branch']} [muted]·[/] {gi['last_commit']}"
            + ("  [warn](uncommitted changes)[/]" if gi["dirty"] else "")
        )


@project_app.command("list")
def project_list() -> None:
    """List projects with git status."""
    from rich.table import Table

    from ..core import projects

    db.init_db()
    rows = projects.list_all()
    if not rows:
        ui.info("koi project nahi. `ira project add <name> <path>`.")
        raise typer.Exit()
    t = Table(border_style="panel.border", header_style="accent")
    t.add_column("project"); t.add_column("branch"); t.add_column("last commit"); t.add_column("")
    for p in rows:
        gi = p.get("git")
        t.add_row(
            p["name"],
            gi["branch"] if gi else "[muted]—[/]",
            (gi["last_commit"][:48] if gi else "[muted]not a repo[/]"),
            "[warn]●[/]" if gi and gi["dirty"] else "",
        )
    ui.console.print(t)


@project_app.command("log")
def project_log(name: str, summary: str) -> None:
    """Log work done on a project (captures git commit)."""
    from ..core import projects

    db.init_db()
    try:
        projects.log_work(name, summary)
        ui.info(f"logged → {name}")
    except ValueError as e:
        ui.console.print(f"[bad]{e}[/]")
        raise typer.Exit(1)


@task_app.command("add")
def task_add(
    title: str,
    project: Optional[str] = typer.Option(None, "--project", "-p"),
    priority: str = typer.Option("med", "--priority", help="low|med|high"),
    due: Optional[str] = typer.Option(None),
) -> None:
    """Add a task (captures current mood)."""
    from ..core import tasks

    db.init_db()
    tid = tasks.add(title, project, priority, due)
    ui.info(f"task #{tid} added ({priority}).")


@task_app.command("list")
def task_list(project: Optional[str] = typer.Option(None, "--project", "-p")) -> None:
    """List open tasks."""
    from ..core import tasks

    db.init_db()
    rows = tasks.list_open(project)
    if not rows:
        ui.info("koi open task nahi. 🎉")
        raise typer.Exit()
    for r in rows:
        pr = {"high": "bad", "med": "warn", "low": "muted"}[r["priority"]]
        proj = f" [muted]· {r['project']}[/]" if r.get("project") else ""
        ui.console.print(f"[muted]#{r['id']}[/] [{pr}]{r['priority']:>4}[/]  {r['title']}{proj}")


@task_app.command("done")
def task_done(task_id: int) -> None:
    """Mark a task done."""
    from ..core import tasks

    db.init_db()
    ui.info("done ✓" if tasks.done(task_id) else f"task #{task_id} nahi mila.")


@app.command()
def voice(wake: bool = typer.Option(False, "--wake", help="Gate on wake word 'Ira'.")) -> None:
    """Talk to Ira by voice (push-to-talk). Needs `pip install -e '.[voice]'`."""
    from ..core import llm

    db.init_db()
    if not llm.ping():
        ui.console.print("[bad]Ollama nahi chal raha.[/]")
        raise typer.Exit(1)
    try:
        from ..voice import loop
    except Exception as e:  # missing voice deps
        ui.console.print(f"[bad]voice deps missing:[/] {e}")
        ui.info("install: pip install -e '.[voice]'  (denoise/wake: '.[voice-pro]')")
        raise typer.Exit(1)
    loop.run(wake=wake)


@app.command("voice-test")
def voice_test(
    seconds: float = typer.Option(6.0, help="Recording length."),
    speak: bool = typer.Option(True, help="Speak Ira's reply via TTS."),
    device: Optional[int] = typer.Option(None, "--device", "-d", help="Input device index."),
    save: Optional[str] = typer.Option(None, "--save", help="Save raw recording to this wav (debug)."),
) -> None:
    """One-shot mic test: record N sec → denoise → STT → Ira → TTS. No stdin needed."""
    import time

    from ..core import assistant, llm

    db.init_db()
    if not llm.ping():
        ui.console.print("[bad]Ollama nahi chal raha.[/]")
        raise typer.Exit(1)
    try:
        from ..voice import capture, denoise, stt, tts
    except Exception as e:
        ui.console.print(f"[bad]voice deps missing:[/] {e}")
        raise typer.Exit(1)

    for n in (3, 2, 1):
        ui.console.print(f"[warn]{n}...[/]")
        time.sleep(1)
    ui.console.print(f"[good]🎙  BOL ab! ({seconds:.0f}s)[/]")
    audio = capture.record_seconds(seconds, device=device)
    import numpy as np

    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    rms = float(np.sqrt(np.mean(audio**2))) if audio.size else 0.0
    ui.info(f"mic level → peak {peak:.3f}  rms {rms:.4f}  ({audio.size} samples)")
    if save:
        import wave as _wave

        with _wave.open(save, "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
        ui.info(f"saved raw → {save}")
    if peak < 1e-3:
        ui.console.print(
            "[bad]mic ne kuch capture nahi kiya (silence).[/] "
            "mic muted/gain-low ho sakta, ya galat input device. "
            "`ira voice-test --device <N>` try kar (devices list niche)."
        )
        for i, d in enumerate(__import__("sounddevice").query_devices()):
            if d["max_input_channels"] > 0:
                ui.console.print(f"  [muted][{i}][/] {d['name']}")
        raise typer.Exit(1)
    ui.info("processing...")
    audio = denoise.reduce(audio)
    text = stt.transcribe(audio)
    if not text:
        ui.console.print("[bad]kuch transcribe nahi hua — mic/volume check kar.[/]")
        raise typer.Exit(1)
    ui.console.print(f"[you]suna ›[/] {text}")
    reply = ui.stream_ira(
        assistant.respond([], text, fast=False, voice=True, source="voice")
    )
    if speak:
        if not tts.speak(reply):
            ui.info("(tts voice nahi mila — `ira voice-setup`)")


@app.command("mic-cal")
def mic_cal(
    device: Optional[int] = typer.Option(None, "--device", "-d", help="Input device index (headset)."),
    pin: bool = typer.Option(True, help="Pin this device in calibration."),
    silero: bool = typer.Option(False, "--silero", help="Enable ML VAD (downloads ~2MB model)."),
) -> None:
    """Calibrate the mic for quiet/whisper office speech (VAD threshold + gain)."""
    import time

    import numpy as np

    from ..core import miccfg
    try:
        from ..voice import capture
    except Exception as e:
        ui.console.print(f"[bad]voice deps missing:[/] {e}")
        raise typer.Exit(1)

    def rms(a: np.ndarray) -> float:
        return float(np.sqrt(np.mean(a ** 2))) if a.size else 0.0

    ui.banner()
    import sounddevice as sd
    ui.info("input devices:")
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0:
            ui.console.print(f"  [muted][{i}][/] {d['name']}")
    ui.info("calibration: pehle 2s CHUP (ambient), fir 3s jaise office me bolega waise (soft/whisper).\n")

    for n in (3, 2, 1):
        ui.console.print(f"[warn]{n}...[/]")
        time.sleep(1)
    ui.console.print("[muted]🤫 chup raho… (ambient)[/]")
    floor = rms(capture.record_seconds(2.0, device=device))
    ui.console.print("[good]🎙  ab DHEERE bol (jaise office me)…[/]")
    speech = rms(capture.record_seconds(3.0, device=device))
    ui.info(f"ambient rms {floor:.4f} · speech rms {speech:.4f}")
    if speech < 1e-4:
        ui.console.print("[bad]kuch capture nahi hua — `ira voice-test --device N` se mic check kar.[/]")
        raise typer.Exit(1)

    cfg = miccfg.load()
    cfg["threshold"] = round(miccfg.threshold_from(floor, speech), 4)
    if pin and device is not None:
        cfg["device"] = device
    if silero:
        from ..voice import vad
        if vad.available() or vad.download():
            cfg["use_silero"] = True
            ui.info("silero ML VAD on (whisper-friendly).")
        else:
            ui.console.print("[warn]silero model download fail — RMS VAD hi rahega.[/]")
    miccfg.save(cfg)
    dev_s = f", device {device}" if (pin and device is not None) else ""
    ui.ira_say(f"calibrate ho gaya — threshold {cfg['threshold']}, "
               f"gain_target {cfg['gain_target']}{dev_s}.")
    ui.info(f"saved → {miccfg.MIC_PATH}")


@app.command("voice-setup")
def voice_setup() -> None:
    """Download Piper TTS voices (one-time, online) + show voice stack status."""
    import urllib.request

    from ..core.config import settings
    from ..voice import tts

    base = "https://huggingface.co/rhasspy/piper-voices/resolve/main"
    voices = {
        settings.voice.tts_voice_en: f"{base}/en/en_US/amy/medium",
        settings.voice.tts_voice_hi: f"{base}/hi/hi_IN/pratham/medium",
    }
    tts.PIPER_DIR.mkdir(parents=True, exist_ok=True)
    for name, url in voices.items():
        if tts.available(name):
            ui.info(f"✓ {name} already present")
            continue
        for ext in (".onnx", ".onnx.json"):
            dst = tts.PIPER_DIR / f"{name}{ext}"
            ui.info(f"downloading {name}{ext} ...")
            try:
                urllib.request.urlretrieve(f"{url}/{name}{ext}", dst)
            except Exception as e:
                ui.console.print(f"[bad]fail:[/] {e}")
                raise typer.Exit(1)
        ui.info(f"✓ {name}")
    ui.info(f"piper voices → {tts.PIPER_DIR}")

    from ..voice import vad
    if vad.available():
        ui.info("✓ silero VAD model already present")
    else:
        ui.info("downloading silero VAD model (~2MB) ...")
        ui.info("✓ silero VAD" if vad.download() else "[warn]silero download fail (optional)")


@app.command()
def checkin() -> None:
    """One proactive mood check-in (Ira asks, you reply)."""
    from ..core import checkin as checkin_mod
    from ..core import llm

    db.init_db()
    if not llm.ping():
        ui.console.print("[bad]Ollama nahi chal raha.[/]")
        raise typer.Exit(1)
    prompt = checkin_mod.opener()
    ui.ira_say(prompt)
    try:
        resp = ui.you_prompt().strip()
    except (EOFError, KeyboardInterrupt):
        ui.console.print()
        raise typer.Exit()
    if not resp:
        raise typer.Exit()
    m, reply = checkin_mod.record(prompt, resp)
    ui.mood_line(m)
    ui.ira_say(reply)


@app.command()
def serve() -> None:
    """Run the background check-in scheduler (notify-send at intervals)."""
    from ..scheduler import run

    run()


@app.command()
def standup() -> None:
    """Auto daily standup from git + work logs + tasks + mood."""
    from ..core import llm, standup as standup_mod

    db.init_db()
    if not llm.ping():
        ui.console.print("[bad]Ollama nahi chal raha.[/]")
        raise typer.Exit(1)
    _data, text = standup_mod.generate()
    ui.ira_say(text)


def _render_dash() -> bool:
    """Print the multi-repo table. Returns False if no projects exist."""
    from rich.table import Table

    from ..core import projects

    rows = projects.list_all()
    if not rows:
        ui.info("koi project nahi. `ira project add <name> <path>`.")
        return False

    t = Table(border_style="panel.border", header_style="accent",
              title=f"[ira]Ira[/] [muted]· {len(rows)} active[/]", title_justify="left")
    t.add_column("project")
    t.add_column("branch")
    t.add_column("●", justify="right")
    t.add_column("↑↓", justify="right")
    t.add_column("last", justify="right")
    for p in rows:
        gi = p.get("git")
        if not gi:
            t.add_row(p["name"], "[muted]not a repo[/]", "", "", "")
            continue
        dirty = f"[warn]✎{gi['dirty_count']}[/]" if gi["dirty_count"] else "[muted]✎0[/]"
        if gi["ahead"] is None:
            ab = "[muted]·[/]"
        else:
            ab = f"[good]↑{gi['ahead']}[/] [bad]↓{gi['behind']}[/]"
        age = gi["age_days"]
        age_s = "[muted]—[/]" if age is None else (
            "today" if age == 0 else f"{age}d")
        if gi["stale"]:
            age_s = f"[warn]⚠ {age_s}[/]"
        t.add_row(p["name"], gi["branch"], dirty, ab, age_s)
    ui.console.print(t)
    ui.info("✎ uncommitted · ↑↓ vs upstream · ⚠ 14d+ no commit")
    return True


def _render_next(show_mood: bool = True) -> None:
    """Print the mood-aware task recommendation."""
    from ..core import tasks

    ranked, m, mode = tasks.recommend()
    if show_mood and m:
        ui.mood_line(m)
    if not ranked:
        ui.info("koi open task nahi. 🎉")
        return
    reason = ("energy kam lag rahi — halka kaam pehle, bhaari baad me."
              if mode == "low" else "energy theek — high-priority pehle nipta.")
    ui.console.print(f"[muted]{reason}[/]")
    for i, r in enumerate(ranked):
        pr = {"high": "bad", "med": "warn", "low": "muted"}[r["priority"]]
        proj = f" [muted]· {r['project']}[/]" if r.get("project") else ""
        due = f" [muted](due {r['due']})[/]" if r.get("due") else ""
        mark = "[accent]→[/]" if i == 0 else " "
        ui.console.print(
            f"{mark} [muted]#{r['id']}[/] [{pr}]{r['priority']:>4}[/]  {r['title']}{proj}{due}")


@app.command()
def dash() -> None:
    """Multi-repo dashboard: branch · dirty · ahead/behind · last commit."""
    db.init_db()
    if not _render_dash():
        raise typer.Exit()


def _notify(title: str, body: str) -> None:
    """Best-effort desktop notification; falls back to stdout."""
    import subprocess

    try:
        subprocess.run(["notify-send", title, body], timeout=5)
    except Exception:
        ui.console.print(f"[accent]{title}[/] {body}")


@app.command()
def brief(
    notify: bool = typer.Option(False, "--notify",
                                help="Short desktop notification (headless/cron-friendly)."),
) -> None:
    """Morning brief: mood + repos + next tasks + standup, ek jagah."""
    from ..core import llm, mood, projects, tasks, standup as standup_mod

    db.init_db()

    if notify:  # headless one-liner, no LLM
        m = mood.latest()
        dirty = sum(1 for p in projects.list_all()
                    if p.get("git") and p["git"]["dirty_count"])
        ranked, _m, _mode = tasks.recommend()
        bits = []
        if m:
            bits.append(f"mood {m['score']}/10 · energy {m['energy']}/10")
        bits.append(f"{dirty} repo dirty")
        if ranked:
            bits.append(f"next: {ranked[0]['title']}")
        _notify("Ira · aaj ka brief", " · ".join(bits))
        raise typer.Exit()

    m = mood.latest()
    greet = "[accent]Subah ka brief[/]" if m is None else "[accent]Aaj ka brief[/]"
    ui.console.print(greet)
    if m:
        ui.mood_line(m)
    ui.console.print()
    _render_dash()
    ui.console.print()
    ui.console.print("[accent]Ab kya karu:[/]")
    _render_next(show_mood=False)
    if llm.ping():
        ui.console.print()
        _data, text = standup_mod.generate()
        ui.ira_say(text)
    else:
        ui.info("(standup ke liye Ollama chahiye)")


@app.command()
def sync() -> None:
    """Auto-capture new git commits across repos into the work log."""
    from ..core import projects

    db.init_db()
    res = projects.sync_worklog()
    if not res:
        ui.info("kuch naya commit nahi — work log up to date.")
        raise typer.Exit()
    for name, n in res.items():
        ui.console.print(f"[good]✓[/] {name}: [accent]{n}[/] commit logged")


@app.command()
def insights() -> None:
    """Mood ↔ kaam: kis project pe mood low/high rehta hai."""
    from rich.table import Table

    from ..core import insights as ins

    db.init_db()
    rows = ins.project_mood()
    if not rows:
        ui.info("abhi correlation ke liye data kam hai — thoda use kar fir dekh.")
        raise typer.Exit()

    t = Table(border_style="panel.border", header_style="accent",
              title="[ira]Mood ↔ kaam[/] [muted]· low → high[/]", title_justify="left")
    t.add_column("project")
    t.add_column("avg mood", justify="right")
    t.add_column("n", justify="right")
    for r in rows:
        c = ui.mood_color(int(round(r["avg_mood"])))
        thin = " [muted](thin)[/]" if r["thin"] else ""
        t.add_row(r["project"], f"[{c}]{r['avg_mood']}/10[/]{thin}", str(r["n"]))
    ui.console.print(t)

    # Deterministic, honest one-liner (no LLM — instant, no gibberish).
    lo = rows[0]
    solid = [r for r in rows if not r["thin"]]
    if len(rows) < 2 or all(r["thin"] for r in rows):
        note = f"{lo['project']} pe mood sabse low ({lo['avg_mood']}/10) — par data abhi thin, pakka nahi."
    else:
        hi = rows[-1]
        tag = " (thin)" if lo["thin"] else ""
        note = (f"{lo['project']} pe mood low ({lo['avg_mood']}/10){tag}, "
                f"{hi['project']} pe sabse high ({hi['avg_mood']}/10).")
    ui.console.print(f"[muted]{note}[/]")


@app.command()
def review(days: int = typer.Option(7, help="Review window in days.")) -> None:
    """Weekly review: mood + kaam + wins + patterns → saved markdown."""
    from ..core import llm, review as review_mod

    db.init_db()
    if not llm.ping():
        ui.console.print("[bad]Ollama nahi chal raha.[/]")
        raise typer.Exit(1)
    path, text = review_mod.generate(days)
    ui.ira_say(text)
    ui.info(f"saved → {path}")


@app.command(name="next")
def next_() -> None:
    """Ab kya karu — mood + priority + due aware task recommendation."""
    db.init_db()
    _render_next()


@app.command()
def do(
    text: str = typer.Argument(..., help="Bola/likha command — router intent pe bhejta hai."),
    llm_fallback: bool = typer.Option(
        True, "--llm-fallback/--no-llm",
        help="Fast-path miss pe LLM se classify kare (2GB: --no-llm)."),
) -> None:
    """Route a command through the intent-router (mic ke bina test/use)."""
    from ..core import actions, assistant, router

    db.init_db()
    res = router.route(text, allow_llm=llm_fallback)
    ui.console.print(f"[muted]→ {res.intent} ({res.via})"
                     + (f" {res.slots}" if res.slots else "") + "[/]")
    if res.intent == "chat":
        from ..core import llm
        if not llm.ping():
            ui.console.print("[bad]Ollama nahi chal raha.[/] (chat ke liye chahiye)")
            raise typer.Exit(1)
        ui.stream_ira(assistant.respond([], text))
        return
    needs, prompt = res.needs_confirm, res.intent
    if res.risky:  # mood-guard: warn before risky action when mood is low
        from ..core import guard, mood
        warn, reason = guard.assess(mood.latest())
        if warn:
            needs, prompt = True, f"{reason} — fir bhi {res.intent}"
            ui.console.print(f"[warn]{reason}.[/]")
    if needs and not typer.confirm(f"pakka {prompt}?"):
        ui.info("cancel kiya.")
        raise typer.Exit()
    if res.intent in {"reboot", "shutdown"}:
        import time
        ui.console.print(f"[warn]{res.intent} 5s me… Ctrl-C se cancel.[/]")
        try:
            for i in range(5, 0, -1):
                ui.console.print(f"[muted]{i}...[/]")
                time.sleep(1)
        except KeyboardInterrupt:
            ui.info("cancel kiya.")
            raise typer.Exit()
    out = actions.dispatch(res)
    if out:
        ui.ira_say(out)


@app.command()
def ask(
    query: str = typer.Argument(..., help="Kya dhoondhna hai memory me."),
    k: int = typer.Option(5, "-k", help="Kitne past entries pull kare."),
) -> None:
    """Apni memory se semantic search — purani baatein/notes/journal dhoondh."""
    from ..core import llm, memory, translit

    db.init_db()
    if not llm.ping():
        ui.console.print("[bad]Ollama nahi chal raha.[/]")
        raise typer.Exit(1)
    hits = memory.recall(query, k=k)
    if not hits:
        ui.info("memory me kuch relevant nahi mila.")
        raise typer.Exit()

    for h in hits:
        snippet = h["text"][:160].replace("\n", " ")
        ui.console.print(f"[muted]({h['type']}, {h['ts'][:10]})[/] {snippet}")
    ui.console.print()

    context = "\n".join(f"- ({h['type']}, {h['ts'][:10]}) {h['text'][:300]}" for h in hits)
    prompt = (
        "ROMAN-SCRIPT HINGLISH me jawab de (Latin letters, casual). Devanagari nahi.\n"
        f"Siddhesh ka sawaal: \"{query}\"\n\n"
        f"Niche uski apni purani baatein hain — SIRF inhi ke aadhar pe jawab de, "
        f"agar inme jawab nahi hai to saaf bol 'memory me ye nahi mila'. Invent mat kar.\n"
        f"{context}\n\nChhota seedha jawab de."
    )
    answer = llm.chat([{"role": "user", "content": prompt}], fast=True,
                      options={"temperature": 0.3})
    ui.ira_say(translit.to_roman(answer))


if __name__ == "__main__":
    app()
