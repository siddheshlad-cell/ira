"""CRM-NM Play Store release ritual (rule 7.7), encoded so it's one command.

versionCode = YYMMDDNN (date + that-day build#), versionName = X.Y.Z, pubspec
version = X.Y.Z+versionCode. Bumps android/app/build.gradle.kts + pubspec.yaml,
builds the prod AAB, and files it under ~/Builds/playstore/YYYY/MM/DD/.

The version math + naming + paths are pure (tested). The file edits and the
`flutter build` are guarded upstream by confirm + mood-guard (release intent is
needs_confirm + risky), since this ships to production.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from datetime import date, datetime
from pathlib import Path
from typing import Optional

_DEFAULT_FLUTTER = (Path.home() / "Projects/crm-nm/mobile_app_crm_flutter"
                    / "flutter_shreenm-main_app")
_DEFAULT_BUILDS = Path.home() / "Builds/playstore"


def flutter_dir() -> Path:
    return Path(os.environ.get("IRA_CRM_FLUTTER_DIR", str(_DEFAULT_FLUTTER)))


def builds_dir() -> Path:
    return Path(os.environ.get("IRA_BUILDS_DIR", str(_DEFAULT_BUILDS)))


def _gradle_path(fl: Path) -> Path:
    return fl / "android/app/build.gradle.kts"


# --- pure version math -----------------------------------------------------

def version_code(d: date, build: int) -> int:
    """YYMMDDNN as an int (e.g. 2026-06-24 build 1 -> 26062401)."""
    return int(d.strftime("%y%m%d")) * 100 + build


def next_build(d: date, current_code: Optional[int]) -> int:
    """Next that-day build#. Increment if current code is already today, else 1."""
    prefix = int(d.strftime("%y%m%d"))
    if current_code and current_code // 100 == prefix:
        return current_code % 100 + 1
    return 1


def aab_filename(now: datetime, code: int) -> str:
    return f"crm-app-prod-{now:%Y-%m-%d_%H%M}_vc{code}.aab"


def dest_dir(base: Path, d: date) -> Path:
    return base / f"{d:%Y}" / f"{d:%m}" / f"{d:%d}"


def plan(version_name: str, now: datetime, current_code: Optional[int],
         base: Optional[Path] = None) -> dict:
    """Assemble the full release plan. Pure (no I/O)."""
    base = base or builds_dir()
    d = now.date()
    build = next_build(d, current_code)
    code = version_code(d, build)
    name = aab_filename(now, code)
    ddir = dest_dir(base, d)
    return {
        "version_name": version_name,
        "version_code": code,
        "build_num": build,
        "pubspec_version": f"{version_name}+{code}",
        "aab_name": name,
        "dest_dir": ddir,
        "dest_path": ddir / name,
    }


# --- file I/O + build (guarded; not unit-tested) ---------------------------

def read_current(fl: Path) -> Optional[tuple[str, int]]:
    """(versionName, versionCode) from the gradle file, or None."""
    try:
        txt = _gradle_path(fl).read_text()
    except OSError:
        return None
    code = re.search(r"versionCode\s*=\s*(\d+)", txt)
    name = re.search(r'versionName\s*=\s*"([^"]+)"', txt)
    if not code or not name:
        return None
    return name.group(1), int(code.group(1))


def apply_versions(plan: dict, fl: Path) -> list[str]:
    """Write versionCode/versionName into gradle.kts + version into pubspec."""
    changed = []
    gp = _gradle_path(fl)
    g = gp.read_text()
    g = re.sub(r"(versionCode\s*=\s*)\d+", rf"\g<1>{plan['version_code']}", g)
    g = re.sub(r'(versionName\s*=\s*")[^"]+(")',
               rf"\g<1>{plan['version_name']}\g<2>", g)
    gp.write_text(g)
    changed.append(str(gp))

    pp = fl / "pubspec.yaml"
    p = pp.read_text()
    p = re.sub(r"(?m)^(version:\s*)\S+", rf"\g<1>{plan['pubspec_version']}", p)
    pp.write_text(p)
    changed.append(str(pp))
    return changed


def build_and_collect(plan: dict, fl: Path):
    """flutter clean + build appbundle (prod) → move AAB to dest. Returns Path
    on success or an error string."""
    try:
        subprocess.run(["flutter", "clean"], cwd=fl, timeout=300,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        r = subprocess.run(
            ["flutter", "build", "appbundle", "--release",
             "--dart-define=ENV=prod"],
            cwd=fl, timeout=1800, capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError) as e:
        return f"{e}"
    if r.returncode != 0:
        tail = (r.stderr or r.stdout).strip().splitlines()
        return tail[-1] if tail else "flutter build failed"
    src = fl / "build/app/outputs/bundle/release/app-release.aab"
    if not src.exists():
        return "AAB output nahi mila (build path badla?)"
    plan["dest_dir"].mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(plan["dest_path"]))
    return plan["dest_path"]
