"""Background scheduler for proactive check-ins (APScheduler).

Run with `ira serve` — fires a desktop notification at the configured interval.
Kept separate from the CLI so it can also back a future daemon/tray app.
"""
from __future__ import annotations

import signal
import subprocess

from apscheduler.schedulers.blocking import BlockingScheduler

from .core.checkin import opener
from .core.config import settings


def _notify(title: str, body: str) -> None:
    # Best-effort local notification; falls back to stdout.
    try:
        subprocess.run(["notify-send", title, body], timeout=5)
    except Exception:
        print(f"\n[{title}] {body}")


def fire_checkin() -> None:
    _notify("Ira", opener() + "\n(run: ira checkin)")


def run() -> None:
    interval = settings.checkin_interval_min
    if interval <= 0:
        print("check-ins disabled (checkin_interval_min=0).")
        return
    sched = BlockingScheduler()
    sched.add_job(fire_checkin, "interval", minutes=interval, id="checkin")
    print(f"Ira check-ins har {interval} min. Ctrl-C to stop.")

    # Clean stop on `systemctl --user stop ira` / logout / shutdown (SIGTERM).
    signal.signal(signal.SIGTERM, lambda *_: sched.shutdown(wait=False))
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        pass
