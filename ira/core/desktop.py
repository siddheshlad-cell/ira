"""Desktop control: media, volume, brightness, clipboard, status, ollama-stop.

KDE Wayland, present tools (playerctl/pactl/brightnessctl/wl-clipboard). Pure
subprocess + /proc reads — no model. The text→argument parsers are pure and
tested; the runners just shell out.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path


def _run(argv: list[str], timeout: int = 10) -> bool:
    try:
        subprocess.run(argv, check=True, timeout=timeout,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


# --- media (playerctl) -----------------------------------------------------

def media_verb(text: str) -> str:
    t = text.lower()
    if re.search(r"\b(agla|next|aage)\b", t):
        return "next"
    if re.search(r"\b(pichla|pichhla|previous|peeche|prev)\b", t):
        return "previous"
    if re.search(r"\b(roko|ruko|pause|thamb)\b", t):
        return "pause"
    if re.search(r"\b(chala|chalu|play|baja|resume)\b", t):
        return "play"
    return "play-pause"  # bare "gaana"/"music" → toggle


def media(text: str) -> str:
    verb = media_verb(text)
    ok = _run(["playerctl", verb])
    return {"next": "agla gaana.", "previous": "pichla gaana.",
            "pause": "roka.", "play": "chalu."}.get(verb, "toggle.") \
        if ok else "koi player nahi chal raha."


# --- volume (pactl) --------------------------------------------------------

def vol_arg(text: str):
    t = text.lower()
    if re.search(r"\b(mute|unmute|chup)\b", t):
        return ("mute", "toggle")
    n = re.search(r"\b(\d{1,3})\b", t)
    if n:
        return ("set", f"{min(int(n.group(1)), 150)}%")
    if re.search(r"\b(badha|up|tez|zyada|increase)\b", t):
        return ("delta", "+10%")
    if re.search(r"\b(kam|down|dheere|ghata|decrease)\b", t):
        return ("delta", "-10%")
    return ("delta", "+10%")


def volume(text: str) -> str:
    kind, val = vol_arg(text)
    sink = "@DEFAULT_SINK@"
    if kind == "mute":
        _run(["pactl", "set-sink-mute", sink, "toggle"])
        return "mute toggle."
    _run(["pactl", "set-sink-volume", sink, val])
    return f"volume {val}."


# --- brightness (brightnessctl) -------------------------------------------

def bri_arg(text: str) -> str:
    t = text.lower()
    if re.search(r"\b(kam|down|dim|dheere|ghata)\b", t):
        return "10%-"
    return "10%+"


def brightness(text: str) -> str:
    _run(["brightnessctl", "set", bri_arg(text)])
    return "brightness adjust."


# --- clipboard (wl-clipboard + wtype keystrokes) ---------------------------

def clip_action(text: str) -> str:
    t = text.lower()
    if re.search(r"\bcopy\b", t):
        return "copy"
    if re.search(r"\bpaste\b", t) and "padho" not in t:
        return "paste"
    return "read"


def clipboard(text: str) -> str:
    action = clip_action(text)
    if action == "read":
        try:
            out = subprocess.run(["wl-paste", "-n"], timeout=5,
                                 capture_output=True, text=True)
        except (OSError, subprocess.SubprocessError):
            return "clipboard padh nahi paaya."
        s = (out.stdout or "").strip()
        return f"clipboard: {s[:200]}" if s else "clipboard khaali hai."
    key = "c" if action == "copy" else "v"
    if shutil.which("wtype"):
        _run(["wtype", "-M", "ctrl", "-k", key, "-m", "ctrl"])
        return f"{action} kiya."
    return "wtype nahi mila."


# --- system status (/proc) -------------------------------------------------

def parse_meminfo(text: str) -> tuple[int, int]:
    """(total_mb, available_mb) from /proc/meminfo contents. Pure."""
    def kb(key):
        m = re.search(rf"^{key}:\s+(\d+) kB", text, re.M)
        return int(m.group(1)) if m else 0
    return kb("MemTotal") // 1024, kb("MemAvailable") // 1024


def _battery() -> str:
    base = Path("/sys/class/power_supply/BAT0")
    try:
        cap = (base / "capacity").read_text().strip()
        st = (base / "status").read_text().strip().lower()
        return f"battery {cap}% ({st})"
    except OSError:
        return ""


def status() -> str:
    import os

    try:
        total, avail = parse_meminfo(Path("/proc/meminfo").read_text())
    except OSError:
        total = avail = 0
    used = total - avail
    load = os.getloadavg()[0]
    du = shutil.disk_usage("/")
    free_gb = du.free // (1024 ** 3)
    bits = [f"RAM {used}/{total} MB used", f"load {load:.1f}",
            f"disk {free_gb}G free"]
    batt = _battery()
    if batt:
        bits.append(batt)
    return " · ".join(bits)


# --- ollama unload (free RAM) ---------------------------------------------

def ollama_stop() -> str:
    from .config import settings

    models = {settings.models.deep, settings.models.fast, settings.models.embed}
    stopped = [m for m in models if _run(["ollama", "stop", m])]
    return (f"{len(stopped)} model unload kiye, RAM free."
            if stopped else "koi model load nahi tha.")
