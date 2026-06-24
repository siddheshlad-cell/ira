"""System power controls — lock/suspend/reboot/shutdown/logout/kill-app.

KDE Wayland, pure subprocess (no model). The risky actions carry needs_confirm
in the intent registry, so the voice loop and `ira do` gate them on an explicit
yes; reboot/shutdown additionally get a cancel window before this runs.
"""
from __future__ import annotations

import os
import shlex
import subprocess
from typing import Optional

from .apps import resolve as _resolve_app

# action -> ordered argv fallbacks (first that succeeds wins).
_ACTIONS: dict[str, list[list[str]]] = {
    "lock":     [["loginctl", "lock-session"]],
    "suspend":  [["systemctl", "suspend"]],
    "reboot":   [["systemctl", "reboot"]],
    "shutdown": [["systemctl", "poweroff"]],
    "logout":   [["qdbus", "org.kde.Shutdown", "/Shutdown",
                  "org.kde.Shutdown.logout"],
                 ["qdbus", "org.kde.ksmserver", "/KSMServer",
                  "logout", "0", "0", "0"]],
}
_SPOKEN = {
    "lock": "lock kiya", "suspend": "sula raha", "reboot": "reboot kar raha",
    "shutdown": "shutdown kar raha", "logout": "logout kar raha",
}


def _try(cmds: list[list[str]]) -> Optional[Exception]:
    """Run argv fallbacks until one succeeds; return the last error or None."""
    last: Optional[Exception] = None
    for argv in cmds:
        try:
            subprocess.run(argv, check=True, timeout=10,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return None
        except (OSError, subprocess.SubprocessError) as e:
            last = e
    return last


def run(action: str) -> str:
    """Execute a power action. Returns a short spoken result."""
    cmds = _ACTIONS.get(action)
    if not cmds:
        return f"'{action}' system action nahi hai."
    err = _try(cmds)
    if err is not None:
        return f"{action} fail: {err}"
    return _SPOKEN.get(action, f"{action} done") + "."


def _target(name: str, apps: Optional[dict[str, str]] = None) -> Optional[str]:
    """Resolve a spoken app name to a killable process basename. Pure."""
    name = (name or "").strip()
    if not name:
        return None
    cmd = _resolve_app(name, apps)
    if cmd:
        return os.path.basename(shlex.split(cmd)[0])
    return name.split()[0]


def kill_app(name: str) -> str:
    """Close a running app by (allowlisted or literal) name via killall."""
    target = _target(name)
    if not target:
        return "kaunsa app band karu? bol '<app> band karo'."
    try:
        cur = subprocess.run(["killall", target], timeout=10,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return f"{target} band nahi hua: {e}"
    if cur.returncode == 0:
        return f"{target} band kar diya."
    return f"{target} chal hi nahi raha (ya naam galat)."
