"""Mood-guard policy + risky-intent routing. Deterministic, no model/mic."""
from ira.core import guard, router


def r(text):
    return router.route(text, allow_llm=False)


def test_guard_no_mood_no_warning():
    assert guard.assess(None) == (False, "")
    assert guard.assess({}) == (False, "")


def test_guard_low_energy_warns():
    warn, reason = guard.assess({"energy": 3, "score": 7})
    assert warn and "energy" in reason


def test_guard_low_score_warns():
    warn, reason = guard.assess({"energy": 7, "score": 3})
    assert warn and "mood" in reason


def test_guard_good_mood_no_warning():
    assert guard.assess({"energy": 8, "score": 8}) == (False, "")


def test_git_push_is_risky_and_confirmed():
    res = r("push kar do")
    assert res.intent == "git_push"
    assert res.needs_confirm and res.risky


def test_git_push_captures_project():
    res = r("crm push kar")
    assert res.intent == "git_push"
    assert res.slots["project"] == "crm"


def test_chat_fallback_not_risky():
    # regression: inserting `risky` must not mark the chat fallback risky
    res = r("aaj mausam accha hai yaar")
    assert res.intent == "chat"
    assert not res.risky and not res.needs_confirm
