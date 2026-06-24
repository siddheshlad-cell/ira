"""Intent registry for the voice/text router — pure stdlib, zero model load.

This module is the *classification knowledge*: regex fast-paths + slot capture.
It imports nothing heavy (only ``re``/``dataclasses``) so routing a command costs
near-zero RAM — the LLM is touched only on a fast-path miss (see ``router.py``).
Most intents (next/dash/mood/task/insights) resolve here and run on pure SQL, so
they work without Ollama at all — ideal for a 2GB box.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

# Filler tokens trimmed from the edges of a captured slot (title/query/text).
_FILLER = {
    "ka", "ki", "ke", "ko", "kar", "karo", "kr", "de", "dede", "do", "le", "lo",
    "me", "mein", "ye", "yeh", "wo", "ek", "zara", "please", "plz", "ira", "abhi",
    "mujhe", "mera", "meri", "hai", "tha", "na", "to", "bhi",
}

# Priority keyword scan for task_add.
_HIGH = re.compile(r"\b(high|urgent|zaroori|zaruri|important|jaldi|asap)\b", re.I)
_LOW = re.compile(r"\b(low|halka|halki|baad me|kabhi bhi|chhota|chota)\b", re.I)


@dataclass(frozen=True)
class Intent:
    name: str
    pattern: re.Pattern
    capture: Optional[str] = None      # "title" | "query" | "text" | "app" | None
    needs_confirm: bool = False        # always confirm (system power, push, …)
    risky: bool = False                # mood-guard: warn+confirm when mood is low
    uses_llm: bool = False             # handler needs Ollama (degrades if down)
    help: str = ""


def _p(rx: str) -> re.Pattern:
    return re.compile(rx, re.I)


# Order = priority. First match wins, so slot-bearing/specific intents come first.
INTENTS: list[Intent] = [
    Intent("stop", _p(r"^\s*(bas|ruk|ruko|band karo|exit|quit|bye|chup)\s*[.!?]*$"),
           help="end the voice loop"),
    Intent("task_add",
           _p(r"\b(task add|add task|naya task|task bana(?:o|de)?|task likh|"
              r"yaad dila(?:de|do|na)?|reminder)\b"),
           capture="title", help="add a task"),
    Intent("task_list",
           _p(r"\b(task list|tasks?\s+(dikha|list|batao|bache|kaun)|"
              r"pending task|open task|kitne task)\b"),
           help="list open tasks"),
    Intent("git_push",
           _p(r"\b(git push|push kar(?:o|de| do)?|push to remote)\b"),
           capture="project", needs_confirm=True, risky=True,
           help="git push a project (rule 3.3 — always confirm)"),
    Intent("release",
           _p(r"\b(release banao|release bana|aab banao|aab bana|"
              r"build (karo|kar|banao)|play ?store)\b"),
           capture="version", needs_confirm=True, risky=True,
           help="CRM prod release: bump version + build AAB (rule 7.7)"),
    Intent("work_log",
           _p(r"\b(aaj ka log|log bana|daily log|work log|kaam ka log)\b"),
           uses_llm=True, help="auto English daily work-log (§10)"),
    Intent("dictate",
           _p(r"\b(dictate|dictation|likhwa(?:o|na)?|bol kar likh|type karwa)\b"),
           help="dictation mode (speak → typed into focused window)"),
    # --- slice-5 desktop/media/pentest (before app_open: media beats "chalu kar")
    Intent("scan",
           _p(r"\b(nmap|nikto|sqlmap|whatweb|scan kar(?:o|do)?)\b"),
           capture="raw", needs_confirm=True,
           help="scoped pentest scan (authorized CRM-NM targets only)"),
    Intent("media",
           _p(r"\b(gaana|gana|song|music|track|playerctl|play|pause|resume|"
              r"next song|previous song)\b"),
           capture="raw", help="media play/pause/next/prev"),
    Intent("volume",
           _p(r"\b(volume|awaaz|aawaz|sound|mute|unmute)\b"),
           capture="raw", help="volume up/down/mute"),
    Intent("brightness",
           _p(r"\b(brightness|screen bright|dim kar|ujala|roshni)\b"),
           capture="raw", help="screen brightness"),
    Intent("clipboard",
           _p(r"\b(clipboard|copy kar(?:o|do)?|paste kar(?:o|do)?)\b"),
           capture="raw", help="clipboard read/copy/paste"),
    Intent("snippet",
           _p(r"\b(snippet|signature|email daal|email type|template daal)\b"),
           capture="raw", help="type a canned snippet (wtype)"),
    Intent("status",
           _p(r"\b(system status|kya chal raha|kitni ram|ram kitni|"
              r"memory kitni|battery|cpu load|disk space)\b"),
           help="system status (ram/load/disk/battery)"),
    Intent("ollama_stop",
           _p(r"\b(ollama band|model unload|unload model|ram free|model band)\b"),
           help="unload ollama models to free RAM"),
    Intent("app_open",
           _p(r"\b(kholo|khol (do|de|do na)|open kar|launch kar|chalu kar(?:o|de)?)\b"),
           capture="app", help="launch an allowlisted app"),
    # --- system power (risky → needs_confirm; reboot/shutdown also cancel-window)
    Intent("reboot",
           _p(r"\b(reboot|restart (system|computer|laptop|pc)|system restart)\b"),
           needs_confirm=True, help="reboot the machine"),
    Intent("shutdown",
           _p(r"\b(shut ?down|power ?off|computer band|system band|laptop band)\b"),
           needs_confirm=True, help="power off the machine"),
    Intent("logout",
           _p(r"\b(log ?out|log ?off|session band)\b"),
           needs_confirm=True, help="log out of the session"),
    Intent("suspend",
           _p(r"\b(suspend|sleep mode|sula do|so jao|so ja)\b"),
           needs_confirm=True, help="suspend (sleep)"),
    Intent("lock",
           _p(r"\b(lock|screen lock|lock kar|taala)\b"),
           help="lock the screen"),
    Intent("app_kill",
           _p(r"\b(band kar(?:o|de| do)?|close kar|kill kar|quit kar)\b"),
           capture="app", needs_confirm=True, help="close a running app"),
    Intent("next",
           _p(r"\b(ab kya karu|kya karu|kya karna|aage kya|next kaam|kaam kya|"
              r"what next|^next$)\b"),
           help="what to do now"),
    Intent("brief",
           _p(r"\b(morning brief|subah ka brief|aaj ka brief|^brief)\b"),
           uses_llm=True, help="morning brief"),
    Intent("standup",
           _p(r"\b(stand ?up|aaj kya hua|kya kiya|aaj kya kiya)\b"),
           uses_llm=True, help="daily standup"),
    Intent("dash",
           _p(r"\b(dash(board)?|repo status|repos|git status|projects? status)\b"),
           help="repo dashboard"),
    Intent("insights",
           _p(r"\b(insight|correlation|mood (kaam|project)|kis project)\b"),
           help="mood-kaam correlation"),
    Intent("mood",
           _p(r"\b(mood|kaisa lag|kaisa chal|mera mann|emotion)\b"),
           help="mood trend"),
    Intent("review",
           _p(r"\b(weekly review|hafte ka review|week ka review|^review)\b"),
           uses_llm=True, help="weekly review"),
    Intent("checkin",
           _p(r"\b(check ?in|haal (pucho|poocho|le))\b"),
           uses_llm=True, help="proactive check-in"),
    Intent("journal",
           _p(r"\b(journal|diary|note kar|likh (le|de|do)|likhna hai)\b"),
           capture="text", uses_llm=True, help="journal an entry"),
    Intent("ask",
           _p(r"\b(yaad (hai|kar|tha|aata)|dhoondh|search|memory|pichl|"
              r"kya bola|kya kaha)\b"),
           capture="query", uses_llm=True, help="search memory"),
]


def _trim(s: str) -> str:
    """Strip punctuation + filler tokens from both edges of a captured slot."""
    toks = re.findall(r"[\w'-]+", s)
    while toks and toks[0].lower() in _FILLER:
        toks.pop(0)
    while toks and toks[-1].lower() in _FILLER:
        toks.pop()
    return " ".join(toks).strip()


def _remainder(text: str, m: re.Match) -> str:
    """Text outside the trigger span — prefer the tail, fall back to the head."""
    tail = _trim(text[m.end():])
    if tail:
        return tail
    return _trim(text[: m.start()])


def extract_slots(intent: Intent, text: str, m: re.Match) -> dict:
    """Pull slot values for a fast-path match. Pure string work, no model."""
    slots: dict = {}
    if intent.capture == "title":
        title = _remainder(text, m)
        if _HIGH.search(text):
            slots["priority"], title = "high", _HIGH.sub("", title)
        elif _LOW.search(text):
            slots["priority"], title = "low", _LOW.sub("", title)
        else:
            slots["priority"] = "med"
        slots["title"] = _trim(title)
        slots["project"] = None
    elif intent.capture == "query":
        slots["query"] = _remainder(text, m) or text.strip()
    elif intent.capture == "text":
        slots["text"] = _remainder(text, m)
    elif intent.capture == "app":
        slots["app"] = _remainder(text, m)
    elif intent.capture == "project":
        slots["project"] = _remainder(text, m) or None
    elif intent.capture == "version":
        v = re.search(r"\d+\.\d+(?:\.\d+)?", text)
        slots["version"] = v.group(0) if v else None
    elif intent.capture == "raw":
        slots["raw"] = text
    return slots


def match(text: str) -> Optional[tuple[Intent, dict]]:
    """First fast-path hit → (intent, slots), else None (caller decides next)."""
    for intent in INTENTS:
        m = intent.pattern.search(text)
        if m:
            return intent, extract_slots(intent, text, m)
    return None
