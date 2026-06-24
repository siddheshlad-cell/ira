"""App launcher with an editable allowlist — only named apps can be launched.

Allowlist lives at ``$IRA_CONFIG_DIR/apps.toml`` (default ~/.config/ira/apps.toml)
as ``spoken-name = "command"``. A first run writes a default file from apps found
on PATH; Siddhesh edits it to add his own. Resolution is alias-aware (substring),
so "code editor kholo" still maps to the ``code`` entry. Nothing outside the
allowlist runs — voice can't launch arbitrary binaries.
"""
from __future__ import annotations

import shlex
import shutil
import subprocess
from typing import Optional

from .config import CONFIG_DIR

APPS_PATH = CONFIG_DIR / "apps.toml"

# Candidate (alias -> command) pairs; only those present on PATH are written.
_CANDIDATES = {
    "browser": ["firefox", "firefox-esr", "google-chrome", "brave-browser"],
    "chrome": ["google-chrome"],
    "brave": ["brave-browser"],
    "code": ["code", "codium"],
    "editor": ["kate", "code", "gedit", "kate"],
    "terminal": ["konsole", "alacritty", "kitty", "xterm"],
    "files": ["dolphin", "nautilus", "thunar"],
    "kate": ["kate"],
    "vlc": ["vlc"],
}


def _default_toml() -> str:
    lines = ["# Ira app allowlist — spoken-name = \"command\". Edit freely.",
             "# Only apps listed here can be voice-launched.", ""]
    for alias, cands in _CANDIDATES.items():
        cmd = next((c for c in cands if shutil.which(c)), None)
        if cmd:
            lines.append(f'{alias} = "{cmd}"')
    return "\n".join(lines) + "\n"


def _ensure_default() -> None:
    if not APPS_PATH.exists():
        APPS_PATH.parent.mkdir(parents=True, exist_ok=True)
        APPS_PATH.write_text(_default_toml())


def load_apps() -> dict[str, str]:
    """Return the {alias: command} allowlist, creating a default on first use."""
    import tomllib

    _ensure_default()
    try:
        with APPS_PATH.open("rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    return {str(k).lower(): str(v) for k, v in data.items() if isinstance(v, str)}


def resolve(name: str, apps: Optional[dict[str, str]] = None) -> Optional[str]:
    """Map a spoken app name to its command. Exact alias first, then substring."""
    apps = load_apps() if apps is None else apps
    name = name.strip().lower()
    if not name:
        return None
    if name in apps:
        return apps[name]
    for alias, cmd in apps.items():
        if alias in name or name in alias:
            return cmd
    return None


def launch(name: str) -> str:
    """Launch an allowlisted app detached. Returns a short spoken result."""
    cmd = resolve(name)
    if not cmd:
        return f"'{name}' allowlist me nahi — `{APPS_PATH}` me add kar."
    try:
        subprocess.Popen(shlex.split(cmd), start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, ValueError) as e:
        return f"{name} launch nahi hua: {e}"
    return f"{name} khol diya."
