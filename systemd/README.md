# Ira systemd user services

Per-user services (login-scoped — they get the mic/audio/D-Bus session, and
systemd stops them automatically on logout/shutdown via SIGTERM).

| Unit | Trigger | Does |
|---|---|---|
| `ira.service` | login (`default.target`) | long-running `ira serve` (proactive check-ins) |
| `ira-login.service` | login (oneshot) | `ira sync` + `ira brief --notify` |
| `ira-brief.timer` | daily 09:00 | morning brief notification |
| `ira-review.timer` | Sun 19:00 | weekly review |

## Install

```bash
cp systemd/ira.service systemd/ira-login.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ira.service ira-login.service
```

Logs: `journalctl --user -u ira -f`. Stop: `systemctl --user stop ira`.

Paths are hardcoded to `/home/user/Projects/ira/.venv/bin/ira` — edit if your
checkout differs. `ira serve` loads no model (~40MB), so it fits the 2GB profile;
the LLM loads only when a check-in fires. To make it truly hands-free later,
switch `ira.service` ExecStart to `ira voice --wake` once wake-word is verified.
