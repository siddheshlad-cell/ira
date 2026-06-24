"""Voice loop: capture → denoise → STT → Ira → TTS. Voice mode uses the fast model."""
from __future__ import annotations

from ..cli import ui
from ..core import actions, assistant, router
from . import capture, denoise, stt, tts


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
    text = stt.transcribe(audio)
    if not text:
        ui.info("samajh nahi aaya, phir bol.")
        return True
    ui.console.print(f"[you]tu ›[/] {text}")

    res = router.route(text)
    if res.intent == "stop":
        tts.speak("phir milte hai.")
        return False
    if res.intent != "chat":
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
