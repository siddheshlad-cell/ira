"""Weekly review: blend mood trend + work (commits/work_log/done tasks) +
mood↔kaam correlation into one Hinglish narrative, saved as markdown.
"""
from __future__ import annotations

import os
from datetime import datetime

from . import insights, llm, mood, projects, translit
from .config import DATA_DIR
from .db import get_conn

REVIEWS_DIR = DATA_DIR / "reviews"
# Weekly review is rare + synthesis-heavy → default to the stronger 7b for a
# coherent Hinglish narrative (loads only for this call, then unloads). Override
# via IRA_REVIEW_MODEL (e.g. the 3b) if RAM is tight even for the weekly run.
REVIEW_MODEL = os.environ.get("IRA_REVIEW_MODEL", "qwen2.5:7b-instruct")


def _window(days: int) -> dict:
    since = f"-{days} days"
    with get_conn() as conn:
        done = [dict(r) for r in conn.execute(
            "SELECT t.title, p.name AS project FROM tasks t "
            "LEFT JOIN projects p ON p.id=t.project_id "
            "WHERE t.status='done' AND t.ts>=datetime('now', ?) ORDER BY t.ts",
            (since,),
        )]
        work = [dict(r) for r in conn.execute(
            "SELECT w.summary, p.name AS project, date(w.ts) AS day FROM work_log w "
            "LEFT JOIN projects p ON p.id=w.project_id "
            "WHERE w.ts>=datetime('now', ?) ORDER BY w.ts",
            (since,),
        )]
    return {"done": done, "work": work}


def _raw_summary(days: int, trends: list[dict], corr: list[dict], w: dict) -> str:
    lines: list[str] = []

    if trends:
        tl = "  ".join(f"{t['day'][5:]}: mood {t['avg_score']}/en {t['avg_energy']}"
                       for t in trends)
        lines.append(f"Mood trend ({days}d):\n  {tl}")
    else:
        lines.append("Mood trend: koi data nahi.")

    if w["work"]:
        by_proj: dict[str, list[str]] = {}
        for x in w["work"]:
            by_proj.setdefault(x["project"] or "-", []).append(x["summary"])
        lines.append("Kaam (work log / commits):")
        for proj, items in by_proj.items():
            lines.append(f"  [{proj}] {len(items)}: " + "; ".join(items[:6]))

    if w["done"]:
        lines.append("Done tasks: " + "; ".join(
            f"{t['title']}" + (f" ({t['project']})" if t['project'] else "")
            for t in w["done"]))

    if corr:
        cl = "; ".join(
            f"{c['project']} {c['avg_mood']}/10" + ("(thin)" if c["thin"] else "")
            for c in corr)
        lines.append(f"Mood↔project (low→high): {cl}")

    return "\n".join(lines) if lines else "Is hafte koi tracked activity nahi."


def generate(days: int = 7) -> tuple[object, str]:
    """Sync latest commits, build the review, save markdown. Returns (path, text)."""
    projects.sync_worklog()  # capture newest commits before reviewing
    trends = mood.trends(days)
    corr = insights.project_mood()
    w = _window(days)
    raw = _raw_summary(days, trends, corr, w)

    prompt = f"""BHASHA RULE (sabse important): pura jawab ROMAN-SCRIPT HINGLISH me \
likh — yaani Latin/English letters me Hindi. Devanagari (देवनागरी) ka ek bhi \
akshar mat use kar. Casual rozmarra Hinglish, shudh/formal Hindi nahi. Technical \
terms English me (commit, repo, RAM, voice, dashboard).

Exact format aisa (sirf STYLE/SCRIPT ka example — content niche ke data se aayega):
## Mood
Is hafte mood thoda upar gaya — start me low tha, ab theek lag raha. Koi pakka pattern nahi abhi.
## Kaam
- ira: multi-repo dash aur work-log sync add kiya.
## Wins
- Dashboard kaam karne laga.
## Pattern
crm-nm pe mood low dikh raha, par data thin hai — abhi pakka nahi.
## Aage
- Denoise wala kaam complete kar.

Upar ka example SIRF script/style ke liye tha — uska content copy mat kar. \
Ab niche pichle {days} din ka ASLI data hai — isi data se apne shabdon me review \
likh (date/number wahi jo data me hai, invent mat kar):

{raw}

Yaad rakh: ROMAN Hinglish only, koi Devanagari nahi. Short, warm par real."""

    text = llm.chat([{"role": "user", "content": prompt}], model=REVIEW_MODEL,
                    options={"temperature": 0.5})
    text = translit.to_roman(text)

    REVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%G-W%V")
    path = REVIEWS_DIR / f"{stamp}.md"
    header = f"# Ira weekly review · {stamp} · {datetime.now():%Y-%m-%d}\n\n"
    path.write_text(header + text + "\n", encoding="utf-8")
    return path, text
