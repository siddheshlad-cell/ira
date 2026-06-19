"""Calm, professional terminal theme for Ira (Rich)."""
from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.theme import Theme

# Soft, low-contrast palette — calm, not flashy.
THEME = Theme(
    {
        "ira": "bold #7aa2f7",       # Ira's voice — soft blue
        "you": "bold #9ece6a",       # user — muted green
        "muted": "#565f89",
        "accent": "#bb9af7",         # lavender
        "good": "#9ece6a",
        "warn": "#e0af68",
        "bad": "#f7768e",
        "panel.border": "#3b4261",
    }
)

console = Console(theme=THEME)


# Mood score (1-10) -> color band.
def mood_color(score: int) -> str:
    if score <= 3:
        return "bad"
    if score <= 6:
        return "warn"
    return "good"


def ira_say(text: str) -> None:
    console.print(Panel(Text(text), title="[ira]Ira[/]", border_style="panel.border",
                        title_align="left", padding=(0, 1)))


def you_prompt() -> str:
    return console.input("[you]tu › [/]")


def info(msg: str) -> None:
    console.print(f"[muted]{msg}[/]")


def stream_ira(tokens) -> str:
    """Print Ira's streamed reply live; return the full text."""
    console.print("[ira]Ira ›[/] ", end="")
    full = []
    for t in tokens:
        full.append(t)
        console.print(t, end="", style="default", highlight=False, markup=False)
    console.print()
    return "".join(full)


def mood_line(m: dict) -> None:
    c = mood_color(m["score"])
    emo = ", ".join(m.get("emotions", []))
    console.print(
        f"[muted]mood:[/] [{c}]{m['score']}/10[/] "
        f"[muted]· energy[/] {m['energy']}/10 [muted]·[/] [accent]{emo}[/]"
    )


def banner() -> None:
    console.print(
        Panel(
            Text.from_markup(
                "[ira]Ira[/]  [muted]· offline mood + work brain[/]\n"
                "[muted]sab kuch local. koi cloud nahi.[/]"
            ),
            border_style="accent",
            padding=(1, 2),
        )
    )
