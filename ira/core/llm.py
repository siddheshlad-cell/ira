"""Ollama brain: chat (stream), structured JSON output, embeddings. All local."""
from __future__ import annotations

from typing import Any, Iterator

from ollama import Client

from .config import settings

_client = Client(host=settings.ollama_host)

# Ira's personality. Hinglish, warm but not fake, concise. Companion + work brain.
SYSTEM_PROMPT = """Tu 'Ira' hai — Siddhesh ka personal offline assistant. Tu uske \
jajbaat (mood/emotions) aur kaam (dev projects) dono samajhti hai.

Style:
- Hinglish me baat kar (Hindi in Latin script + technical English for code/paths).
- Warm aur empathetic, par fake ya over-positive nahi. Real dost jaisa.
- Concise. Zyada lambi lecture nahi — jitna chahiye utna.
- Jab Siddhesh low/thaka lage, pehle feeling acknowledge kar, fir halka practical step.
- Jab kaam ki baat ho, specific aur actionable bol.
- Tu fully offline hai — privacy uska bharosa hai, yeh kabhi mat tod.

Tujhe context me uski purani baatein, recent mood, aur active projects mil sakte hain — \
unhe naturally use kar, par robotic mat ho."""


def chat_stream(
    messages: list[dict[str, str]], fast: bool = False, model: str | None = None,
    options: dict[str, Any] | None = None,
) -> Iterator[str]:
    """Stream a Hinglish reply token-by-token. `model` overrides the deep/fast pick;
    `options` passes Ollama sampling params (e.g. {'temperature': 0.4})."""
    model = model or (settings.models.fast if fast else settings.models.deep)
    full = [{"role": "system", "content": SYSTEM_PROMPT}, *messages]
    for chunk in _client.chat(model=model, messages=full, stream=True,
                              options=options, keep_alive=settings.models.keep_alive):
        yield chunk["message"]["content"]


def chat(messages: list[dict[str, str]], fast: bool = False,
         model: str | None = None, options: dict[str, Any] | None = None) -> str:
    return "".join(chat_stream(messages, fast=fast, model=model, options=options))


def structured(prompt: str, schema: dict[str, Any], fast: bool = True) -> dict[str, Any]:
    """Force a JSON object matching `schema` (Ollama structured output)."""
    import json

    model = settings.models.fast if fast else settings.models.deep
    resp = _client.chat(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        format=schema,
        options={"temperature": 0},
        keep_alive=settings.models.keep_alive,
    )
    return json.loads(resp["message"]["content"])


def embed(text: str) -> list[float]:
    """Embedding vector for semantic recall."""
    resp = _client.embeddings(model=settings.models.embed, prompt=text,
                              keep_alive=settings.models.keep_alive)
    return list(resp["embedding"])


def ping() -> bool:
    try:
        _client.list()
        return True
    except Exception:
        return False
