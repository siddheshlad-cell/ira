"""Voice loop: capture → denoise → STT → Ira → TTS. Voice mode uses the fast model."""
from __future__ import annotations

from ..cli import ui
from ..core import actions, assistant, confirm, miccfg, router
from . import capture, denoise, stt, tts
from . import typing as vtype

_DICTATE_END = {"bas", "ruk", "stop", "stop dictation", "band karo",
                "dictation band", "khatam"}


def _listen() -> str:
    """Record one utterance → denoised STT text (empty if nothing heard)."""
    audio = capture.record_until_silence()
    if audio.size == 0:
        return ""
    return stt.transcribe(denoise.reduce(audio))


def _confirm_voice(label: str) -> bool:
    """Ask + listen for an explicit yes. Anything else = no (safe default)."""
    ui.console.print(f"[warn]confirm:[/] {label}? 'haan' ya 'na' bol.")
    tts.speak(f"pakka {label}? haan ya na bol.")
    ans = _listen()
    ui.console.print(f"[you]tu ›[/] {ans}")
    return confirm.is_yes(ans)


def _cancel_window(label: str, secs: int = 5) -> bool:
    """Countdown before an irreversible action. Ctrl-C aborts. True = proceed."""
    import time

    ui.console.print(f"[warn]{label} {secs}s me… Ctrl-C se cancel.[/]")
    tts.speak(f"{label} {secs} second me. cancel karna ho to ruk.")
    try:
        for i in range(secs, 0, -1):
            ui.console.print(f"[muted]{i}...[/]")
            time.sleep(1)
    except KeyboardInterrupt:
        return False
    return True


def _dictation_mode() -> None:
    """Speak → type into the focused window until an end word is heard."""
    import time

    if not vtype.available():
        ui.console.print("[bad]wtype nahi mila — dictation ke liye chahiye.[/]")
        tts.speak("dictation ke liye wtype chahiye.")
        return
    ui.info("dictation ON — focused window me type hoga. 'bas'/'stop' se nikal. "
            "Target window 2s me focus kar le...")
    tts.speak("dictation on. target window khol le. bol.")
    time.sleep(2)  # let the user alt-tab to the real target window
    while True:
        try:
            text = _listen()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            continue
        if text.lower().strip(" .!?") in _DICTATE_END:
            break
        out = vtype.transform(text)
        if out and vtype.type_text(out + " "):
            ui.console.print(f"[muted]⌨ {out}[/]")
    ui.info("dictation off.")
    tts.speak("dictation band.")


def _handle_turn(history: list[dict[str, str]]) -> bool:
    """One hands-free turn (auto silence-stop). Returns False to end the loop.

    Each utterance is routed first: a command runs its action and speaks the
    result; only conversational turns fall through to Ira's companion chat.
    Command turns are kept out of `history` so the chat context stays clean.
    """
    audio = capture.record_until_silence()
    if audio.size == 0:
        ui.info("kuch suna nahi — phir bol.")
        return True
    audio = denoise.reduce(audio)
    text, conf = stt.transcribe_conf(audio)
    if not text:
        ui.info("samajh nahi aaya, phir bol.")
        return True
    if miccfg.low_confidence(conf["avg_logprob"], conf["no_speech"]):
        ui.info("saaf nahi suna — thoda paas aake ya clear bol.")
        tts.speak("thoda paas aake ya clear bol, saaf nahi suna.")
        return True
    ui.console.print(f"[you]tu ›[/] {text}")

    res = router.route(text)
    if res.intent == "stop":
        tts.speak("phir milte hai.")
        return False
    if res.intent == "dictate":
        _dictation_mode()
        return True
    if res.intent != "chat":
        needs, prompt = res.needs_confirm, res.intent
        if res.risky:  # mood-guard: Ira's unique signal — warn when low
            from ..core import guard, mood as mood_mod
            warn, reason = guard.assess(mood_mod.latest())
            if warn:
                needs, prompt = True, f"{reason}, fir bhi {res.intent}"
                ui.console.print(f"[warn]{reason}.[/]")
        if needs and not _confirm_voice(prompt):
            ui.info("cancel kiya.")
            tts.speak("theek hai, cancel.")
            return True
        if res.intent in {"reboot", "shutdown"} and not _cancel_window(res.intent):
            ui.info("cancel kiya.")
            tts.speak("cancel.")
            return True
        ui.console.print(f"[muted]→ {res.intent}[/]")
        out = actions.dispatch(res)
        if out:
            ui.ira_say(out)
            tts.speak(out)
        return True

    reply = ui.stream_ira(
        assistant.respond(history, text, fast=False, voice=True, source="voice")
    )
    history.append({"role": "user", "content": text})
    history.append({"role": "assistant", "content": reply})
    if not tts.speak(reply):
        ui.info("(tts voice model nahi mila — sirf text. `ira voice-setup` dekh.)")
    return True


def run(wake: bool = False) -> None:
    """Push-to-talk voice loop. If wake=True, gate each turn on the wake word."""
    ui.banner()
    ui.info("voice mode — hands-free. Bol, ruk jaana; turn khud complete hoga. "
            "'bas'/'ruk' bolke ya Ctrl-C se band.\n")
    history: list[dict[str, str]] = []
    while True:
        try:
            if wake:
                from . import wakeword

                ui.info(f"'{wakeword.settings.voice.wake_word}' bol ke bula...")
                wakeword.listen()
            if not _handle_turn(history):
                break
        except (EOFError, KeyboardInterrupt):
            ui.console.print("\n[muted]phir milte hai.[/]")
            break
        except RuntimeError as e:
            ui.console.print(f"[bad]{e}[/]")
            break
