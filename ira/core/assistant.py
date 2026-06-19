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


def respond(
    history: list[dict[str, str]], user_text: str, k: int = 5, fast: bool = False
) -> Iterator[str]:
    """Stream a reply. Stores the user turn (+mood) and grounds in memory.
    `history` is the in-session [{'role','content'}] list (without this turn)."""
    entry_id = memory.add_entry(user_text, type="chat", source="text")
    mood.record(entry_id, user_text)

    ctx_parts = [_context_block(), _recall_block(user_text, k)]
    ctx = "\n\n".join(p for p in ctx_parts if p)

    messages: list[dict[str, str]] = []
    if ctx:
        messages.append({"role": "system", "content": ctx})
    messages.extend(history)
    messages.append({"role": "user", "content": user_text})

    yield from llm.chat_stream(messages, fast=fast)
