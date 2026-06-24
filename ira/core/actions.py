"""Intent handlers → short, speakable Hinglish replies.

Every handler lazy-imports its core module, so dispatching one command pulls in
only what that command needs. The SQL-backed handlers (next/dash/mood/task_*/
insights/brief) touch no model at all — they run on a 2GB box with Ollama off.
LLM-backed handlers degrade to a one-line hint when Ollama isn't up.
"""
from __future__ import annotations

from .router import RouterResult

_LLM_DOWN = "iske liye Ollama chahiye — abhi nahi chal raha. `ollama serve` start kar."


def _llm_up() -> bool:
    from . import llm
    return llm.ping()


# --- deterministic, model-free handlers -----------------------------------

def _next(slots: dict) -> str:
    from . import tasks
    ranked, _m, mode = tasks.recommend()
    if not ranked:
        return "koi open task nahi. 🎉"
    reason = ("energy kam — halka kaam pehle." if mode == "low"
              else "energy theek — high-priority pehle.")
    out = f"{reason} Pehle: {ranked[0]['title']}."
    rest = ", ".join(r["title"] for r in ranked[1:])
    return out + (f" Fir {rest}." if rest else "")


def _dash(slots: dict) -> str:
    from . import projects
    rows = projects.list_all()
    if not rows:
        return "koi project register nahi. `ira project add` se jod."
    dirty = [(p["name"], p["git"]["dirty_count"]) for p in rows
             if p.get("git") and p["git"]["dirty_count"]]
    if not dirty:
        return f"{len(rows)} repo, sab clean. ✓"
    parts = ", ".join(f"{n} pe {c}" for n, c in dirty)
    return f"{len(rows)} repo me se {len(dirty)} dirty — {parts} uncommitted."


def _mood(slots: dict) -> str:
    from . import mood
    m = mood.latest()
    if not m:
        return "abhi koi mood data nahi. `ira journal` se shuru kar."
    return (f"mood {m['score']}/10, energy {m['energy']}/10 — "
            f"{', '.join(m['emotions'])}.")


def _task_list(slots: dict) -> str:
    from . import tasks
    rows = tasks.list_open()
    if not rows:
        return "koi open task nahi. 🎉"
    head = "; ".join(f"{r['title']} ({r['priority']})" for r in rows[:5])
    extra = f" +{len(rows) - 5} aur." if len(rows) > 5 else ""
    return f"{len(rows)} open task: {head}.{extra}"


def _task_add(slots: dict) -> str:
    from . import tasks
    title = (slots.get("title") or "").strip()
    if not title:
        return "task ka naam nahi mila — bol 'task add <kaam>'."
    prio = slots.get("priority") or "med"
    tid = tasks.add(title, slots.get("project"), prio)
    return f"task #{tid} add kiya: {title} ({prio})."


def _insights(slots: dict) -> str:
    from . import insights
    rows = insights.project_mood()
    if not rows:
        return "abhi correlation ke liye data kam hai — thoda use kar."
    lo = rows[0]
    if len(rows) < 2:
        thin = " (data abhi thin)" if lo["thin"] else ""
        return f"{lo['project']} pe mood {lo['avg_mood']}/10{thin}."
    hi = rows[-1]
    return (f"{lo['project']} pe mood sabse low ({lo['avg_mood']}/10), "
            f"{hi['project']} pe high ({hi['avg_mood']}/10).")


def _brief(slots: dict) -> str:
    """Deterministic spoken brief — no LLM (cheap, works at 2GB)."""
    from . import mood, projects, tasks
    m = mood.latest()
    dirty = sum(1 for p in projects.list_all()
                if p.get("git") and p["git"]["dirty_count"])
    ranked, _m, _mode = tasks.recommend()
    bits = []
    if m:
        bits.append(f"mood {m['score']}/10, energy {m['energy']}/10")
    bits.append(f"{dirty} repo dirty")
    if ranked:
        bits.append(f"pehle: {ranked[0]['title']}")
    return " · ".join(bits) if bits else "aaj ke liye kuch khaas nahi."


def _app_open(slots: dict) -> str:
    from . import apps
    name = (slots.get("app") or "").strip()
    if not name:
        return "kaunsa app? bol '<app> kholo'."
    return apps.launch(name)


def _dictate(slots: dict) -> str:
    # Real dictation is a voice-loop sub-mode; here (text/`ira do`) just guide.
    return "dictation sirf voice mode me — `ira voice` me 'dictate' bol."


def _power(action: str):
    def handler(slots: dict) -> str:
        from . import system
        return system.run(action)
    return handler


def _app_kill(slots: dict) -> str:
    from . import system
    return system.kill_app(slots.get("app", ""))


def _git_push(slots: dict) -> str:
    """git push a registered project. Always confirm + mood-guard upstream."""
    import subprocess

    from . import projects
    name = (slots.get("project") or "").strip()
    if name:
        proj = projects.get(name)
        if not proj:
            return f"project '{name}' nahi mila. `ira project add` se jod."
    else:
        cands = [p for p in projects.list_all() if p.get("path")]
        if len(cands) != 1:
            return ("kaunsa project push karu? bol 'push kar <project>'."
                    if cands else "koi project register nahi.")
        proj = cands[0]
    path = proj.get("path")
    if not path:
        return f"{proj['name']} ka path nahi pata."
    try:
        out = subprocess.run(["git", "-C", path, "push"], timeout=120,
                             capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError) as e:
        return f"push fail: {e}"
    if out.returncode == 0:
        return f"{proj['name']} push ho gaya."
    tail = (out.stderr or out.stdout).strip().splitlines()
    return f"{proj['name']} push fail: {tail[-1] if tail else 'unknown'}"


def _media(slots: dict) -> str:
    from . import desktop
    return desktop.media(slots.get("raw", ""))


def _volume(slots: dict) -> str:
    from . import desktop
    return desktop.volume(slots.get("raw", ""))


def _brightness(slots: dict) -> str:
    from . import desktop
    return desktop.brightness(slots.get("raw", ""))


def _clipboard(slots: dict) -> str:
    from . import desktop
    return desktop.clipboard(slots.get("raw", ""))


def _status(slots: dict) -> str:
    from . import desktop
    return desktop.status()


def _ollama_stop(slots: dict) -> str:
    from . import desktop
    return desktop.ollama_stop()


def _snippet(slots: dict) -> str:
    from . import snippets
    text = snippets.resolve(slots.get("raw", ""))
    if not text:
        return "wo snippet nahi mila — `~/.config/ira/snippets.toml` me dekh."
    text = text.replace("\\n", "\n")
    from ..voice import typing as vtype
    if vtype.type_text(text):
        return "snippet type kar diya."
    return text  # wtype missing → at least show it


def _scan(slots: dict) -> str:
    from . import pentest
    return pentest.scan(slots.get("raw", ""))


def _stop(slots: dict) -> str:
    return "phir milte hai."


# --- LLM-backed handlers (degrade gracefully) -----------------------------

def _standup(slots: dict) -> str:
    if not _llm_up():
        return _LLM_DOWN
    from . import standup
    _d, text = standup.generate()
    return text


def _ask(slots: dict) -> str:
    if not _llm_up():
        return _LLM_DOWN
    from . import llm, memory, translit
    query = (slots.get("query") or "").strip()
    if not query:
        return "kya dhoondhu? bol."
    hits = memory.recall(query, k=5)
    if not hits:
        return "memory me kuch relevant nahi mila."
    context = "\n".join(
        f"- ({h['type']}, {h['ts'][:10]}) {h['text'][:300]}" for h in hits)
    prompt = (
        "ROMAN-SCRIPT HINGLISH me jawab de (Latin letters, casual). Devanagari nahi.\n"
        f'Siddhesh ka sawaal: "{query}"\n\n'
        "Niche uski apni purani baatein hain — SIRF inhi ke aadhar pe jawab de, "
        "agar nahi hai to saaf bol 'memory me ye nahi mila'. Invent mat kar.\n"
        f"{context}\n\nChhota seedha jawab de."
    )
    answer = llm.chat([{"role": "user", "content": prompt}], fast=True,
                      options={"temperature": 0.3})
    return translit.to_roman(answer)


def _journal(slots: dict) -> str:
    if not _llm_up():
        return _LLM_DOWN
    from . import journal
    text = (slots.get("text") or "").strip()
    if not text:
        return "journal me kya likhu? bol."
    _id, m, reflection = journal.write(text)
    return reflection


def _checkin(slots: dict) -> str:
    if not _llm_up():
        return _LLM_DOWN
    from . import checkin
    return checkin.opener()


def _release(slots: dict) -> str:
    """CRM prod release (rule 7.7). Confirm + mood-guard happen upstream."""
    from datetime import datetime

    from . import release
    fl = release.flutter_dir()
    if not fl.exists():
        return f"CRM flutter dir nahi mila: {fl}"
    cur = release.read_current(fl)
    vname = (slots.get("version") or "").strip() or (cur[0] if cur else "")
    if not vname:
        return "versionName chahiye — bol 'release banao 1.3.1'."
    pl = release.plan(vname, datetime.now(), cur[1] if cur else None)
    release.apply_versions(pl, fl)
    res = release.build_and_collect(pl, fl)
    if not isinstance(res, str):
        return f"release {vname} (vc {pl['version_code']}) ready → {res}"
    return f"version {vname}+{pl['version_code']} set, par build fail: {res}"


def _work_log(slots: dict) -> str:
    if not _llm_up():
        return _LLM_DOWN
    from datetime import datetime

    from . import worklog
    path = worklog.generate(datetime.now())
    return f"aaj ka log ban gaya → {path}"


def _review(slots: dict) -> str:
    if not _llm_up():
        return _LLM_DOWN
    from . import review
    _path, text = review.generate(7)
    return text


HANDLERS = {
    "next": _next,
    "dash": _dash,
    "mood": _mood,
    "task_list": _task_list,
    "task_add": _task_add,
    "insights": _insights,
    "brief": _brief,
    "app_open": _app_open,
    "dictate": _dictate,
    "lock": _power("lock"),
    "suspend": _power("suspend"),
    "reboot": _power("reboot"),
    "shutdown": _power("shutdown"),
    "logout": _power("logout"),
    "app_kill": _app_kill,
    "git_push": _git_push,
    "media": _media,
    "volume": _volume,
    "brightness": _brightness,
    "clipboard": _clipboard,
    "status": _status,
    "ollama_stop": _ollama_stop,
    "snippet": _snippet,
    "scan": _scan,
    "stop": _stop,
    "standup": _standup,
    "ask": _ask,
    "journal": _journal,
    "checkin": _checkin,
    "review": _review,
    "release": _release,
    "work_log": _work_log,
}


def dispatch(result: RouterResult) -> str | None:
    """Run the handler for a routed intent. Returns spoken text, or None for
    `chat` (the caller should fall through to the conversational path)."""
    if result.intent == "chat":
        return None
    fn = HANDLERS.get(result.intent)
    return fn(result.slots) if fn else None
