"""Route an utterance to an intent. Fast-path (regex) first, LLM only on miss.

RAM budget: the fast-path (``intents.match``) loads no model and resolves the
common commands instantly. The LLM fallback is *opt-out* via ``IRA_ROUTER_LLM=0``
— on a 2GB box leave it off and the router stays pure-regex (a miss → ``chat``,
which the voice loop already handles). The deep/fast 3B model then loads only
when you actually talk to Ira, never just to classify a command.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from . import intents

# Intents the LLM fallback is allowed to emit (mirror of the registry + chat).
_LLM_INTENTS = [i.name for i in intents.INTENTS] + ["chat"]

_FALLBACK_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": _LLM_INTENTS},
        "title": {"type": "string"},
        "project": {"type": "string"},
        "priority": {"type": "string", "enum": ["low", "med", "high"]},
        "query": {"type": "string"},
        "text": {"type": "string"},
    },
    "required": ["intent"],
}

_FALLBACK_PROMPT = (
    "Classify Siddhesh's Hinglish command into ONE intent. Intents:\n"
    "- next: what should I do now / kya karu\n"
    "- task_add: add a task/reminder (fill `title`, `priority`)\n"
    "- task_list: show open tasks\n"
    "- brief / standup / dash / mood / insights / review / checkin\n"
    "- journal: record a feeling/journal (fill `text`)\n"
    "- ask: search his own past notes/memory (fill `query`)\n"
    "- stop: end\n"
    "- chat: anything emotional/conversational that is NOT a command\n"
    'Command: "{text}"\nReturn JSON only.'
)


@dataclass(frozen=True)
class RouterResult:
    intent: str
    slots: dict = field(default_factory=dict)
    via: str = "fast"               # "fast" | "llm" | "fallback"
    needs_confirm: bool = False
    risky: bool = False             # mood-guard: warn+confirm when mood is low
    uses_llm: bool = False


def _llm_enabled() -> bool:
    return os.environ.get("IRA_ROUTER_LLM", "1") != "0"


def _meta(name: str) -> intents.Intent | None:
    return next((i for i in intents.INTENTS if i.name == name), None)


def route(text: str, allow_llm: bool | None = None) -> RouterResult:
    """Classify `text`. Fast-path always runs; LLM fallback only on a miss."""
    text = text.strip()
    hit = intents.match(text)
    if hit:
        intent, slots = hit
        return RouterResult(intent.name, slots, "fast",
                            intent.needs_confirm, intent.risky, intent.uses_llm)

    use_llm = _llm_enabled() if allow_llm is None else allow_llm
    if use_llm:
        try:
            from . import llm
            if llm.ping():
                data = llm.structured(_FALLBACK_PROMPT.format(text=text),
                                      _FALLBACK_SCHEMA, fast=True)
                name = data.get("intent", "chat")
                slots = {k: data[k] for k in ("title", "project", "priority",
                                              "query", "text") if data.get(k)}
                meta = _meta(name)
                return RouterResult(name, slots, "llm",
                                    meta.needs_confirm if meta else False,
                                    meta.risky if meta else False,
                                    meta.uses_llm if meta else True)
        except Exception:
            pass  # Ollama down / parse error → degrade to chat, never crash

    return RouterResult("chat", {"text": text}, "fallback", uses_llm=True)
