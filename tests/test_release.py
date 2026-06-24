"""CRM release ritual math + routing, and work-log path. Pure — no flutter."""
from datetime import date, datetime
from pathlib import Path

from ira.core import release, router, worklog


def r(text):
    return router.route(text, allow_llm=False)


# --- version math ----------------------------------------------------------

def test_version_code_yymmddnn():
    assert release.version_code(date(2026, 6, 24), 1) == 26062401
    assert release.version_code(date(2026, 6, 24), 12) == 26062412


def test_next_build_increments_same_day():
    assert release.next_build(date(2026, 6, 24), 26062402) == 3


def test_next_build_resets_on_new_day():
    assert release.next_build(date(2026, 6, 24), 26062002) == 1
    assert release.next_build(date(2026, 6, 24), None) == 1


def test_aab_filename():
    assert (release.aab_filename(datetime(2026, 6, 24, 14, 30), 26062401)
            == "crm-app-prod-2026-06-24_1430_vc26062401.aab")


def test_dest_dir():
    assert release.dest_dir(Path("/b"), date(2026, 6, 24)) == Path("/b/2026/06/24")


def test_plan_assembles():
    pl = release.plan("1.3.1", datetime(2026, 6, 24, 14, 30), 26062002,
                      base=Path("/b"))
    assert pl["version_code"] == 26062401
    assert pl["pubspec_version"] == "1.3.1+26062401"
    assert pl["dest_path"] == Path("/b/2026/06/24") / pl["aab_name"]


# --- routing ---------------------------------------------------------------

def test_release_routing_captures_version_and_is_guarded():
    res = r("release banao 1.3.1")
    assert res.intent == "release"
    assert res.slots["version"] == "1.3.1"
    assert res.needs_confirm and res.risky


def test_release_without_version():
    res = r("aab banao")
    assert res.intent == "release"
    assert res.slots["version"] is None


def test_work_log_routing():
    assert r("aaj ka log bana").intent == "work_log"


# --- work-log path ---------------------------------------------------------

def test_daily_log_path():
    p = worklog.daily_log_path(datetime(2026, 6, 24, 9, 15))
    assert p == Path.home() / "Logs/prompts/2026/06/24/09-15_daily-work-log.md"
