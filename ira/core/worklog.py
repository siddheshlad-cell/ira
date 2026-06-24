"""Auto daily work-log: today's git + tasks → professional English markdown.

Automates Siddhesh's daily prompt-log habit (CLAUDE.md §10): one command turns
the day's tracked activity into a clean English log filed under
~/Logs/prompts/YYYY/MM/DD/HH-MM_<slug>.md. LLM-backed (English, not Hinglish).
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

LOGS_ROOT = Path.home() / "Logs/prompts"


def daily_log_path(now: datetime, slug: str = "daily-work-log") -> Path:
    """~/Logs/prompts/YYYY/MM/DD/HH-MM_<slug>.md. Pure."""
    return (LOGS_ROOT / f"{now:%Y}" / f"{now:%m}" / f"{now:%d}"
            / f"{now:%H-%M}_{slug}.md")


def _mode() -> str:
    try:
        m = (Path.home() / ".claude/current-mode").read_text().strip().lower()
        return m if m in {"web", "android", "general"} else "general"
    except OSError:
        return "general"


def _raw_activity(d: dict) -> str:
    lines = []
    for proj, cs in d["commits"].items():
        lines.append(f"{proj} commits:\n  " + "\n  ".join(cs))
    if d["work_logs"]:
        lines.append("work notes:\n  " + "\n  ".join(
            f"[{w['project'] or '-'}] {w['summary']}" for w in d["work_logs"]))
    if d["done"]:
        lines.append("completed tasks:\n  " + "\n  ".join(
            t["title"] for t in d["done"]))
    return "\n".join(lines) if lines else "No tracked activity today."


def generate(now: datetime) -> Path:
    """Build today's log from standup data, write it, return the path."""
    from . import llm, standup

    d = standup.gather()
    raw = _raw_activity(d)
    prompt = (
        "Write a concise PROFESSIONAL TECHNICAL ENGLISH daily work log from the "
        "raw activity below. Third-person-friendly, factual. No preamble. "
        "Sections: '## Work done' (bullets) and '## Next' (1-3 bullets). "
        "Do not invent anything beyond the data.\n\n"
        f"Raw activity:\n{raw}\n"
    )
    body = llm.chat([{"role": "user", "content": prompt}], fast=False,
                    options={"temperature": 0.4})
    front = (f"---\ndate: {now:%Y-%m-%d}\ntime: {now:%H:%M}\n"
             f"task: Daily Work Log\nmode: {_mode()}\n---\n\n"
             f"# Daily Work Log — {now:%Y-%m-%d}\n\n")
    path = daily_log_path(now)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(front + body.strip() + "\n")
    return path
