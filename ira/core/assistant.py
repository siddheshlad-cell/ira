"""Orchestrator: build context (memory + mood) and stream Ira's reply."""
from __future__ import annotations

from typing import Iterator

from . import llm, memory, mood


def _context_block() -> str:
    """Recent mood + a hint, as a system note for grounding."""
    m = mood.latest()
    if not m:
        return ""
    return (
        f"[Context] Siddhesh ka recent mood: {', '.join(m['emotions'])} "
        f"(score {m['score']}/10, energy {m['energy']}/10). "
        f"Ise dhyan me rakh, par har baar mention mat kar."
    )


def _recall_block(query: str, k: int) -> str:
    hits = memory.recall(query, k=k)
    if not hits:
        return ""
    lines = [f"- ({h['type']}, {h['ts'][:10]}) {h['text'][:200]}" for h in hits]
    return "[Yaad-daasht — purani relevant baatein]\n" + "\n".join(lines)


_VOICE_NOTE = (
    "[Voice mode] Reply sirf 1-2 chhote sentence me de. Devanagari (Hindi script) me "
    "likh — Hinglish bol, common English words bhi Devanagari me (jaise 'ऑफिस', 'ब्रेक', "
    "'प्रोजेक्ट'). Koi list/bullet nahi — natural, jaise koi awaaz me pyaar se jawab de rahi ho."
)


def respond(
    history: list[dict[str, str]], user_text: str, k: int = 5,
    fast: bool = False, voice: bool = False, source: str = "text",
) -> Iterator[str]:
    """Stream a reply. Stores the user turn (+mood) and grounds in memory.
    `history` is the in-session [{'role','content'}] list (without this turn).
    `voice=True` → short, Roman-Hinglish replies tuned for TTS."""
    entry_id = memory.add_entry(user_text, type="chat", source=source)
    mood.record(entry_id, user_text)

    ctx_parts = [_context_block(), _recall_block(user_text, k)]
    if voice:
        ctx_parts.insert(0, _VOICE_NOTE)
    ctx = "\n\n".join(p for p in ctx_parts if p)

    messages: list[dict[str, str]] = []
    if ctx:
        messages.append({"role": "system", "content": ctx})
    messages.extend(history)
    messages.append({"role": "user", "content": user_text})

    yield from llm.chat_stream(messages, fast=fast)
