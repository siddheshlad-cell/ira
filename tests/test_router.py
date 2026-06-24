"""Router fast-path classification + slot extraction + model-free handlers.

All deterministic — no Ollama. LLM fallback is forced off (allow_llm=False).
"""
from ira.core import actions, intents, router


def r(text):
    return router.route(text, allow_llm=False)


def test_command_intents_classify():
    cases = {
        "ab kya karu": "next",
        "aaj ka brief": "brief",
        "standup sunao": "standup",
        "repo status batao": "dash",
        "mera mood kaisa hai": "mood",
        "task list dikha": "task_list",
        "kis project pe mood low": "insights",
        "bas": "stop",
    }
    for text, intent in cases.items():
        assert r(text).intent == intent, text


def test_fast_path_sets_via_fast():
    res = r("ab kya karu")
    assert res.via == "fast"


def test_task_add_extracts_title_and_priority():
    res = r("task add roti laana urgent")
    assert res.intent == "task_add"
    assert res.slots["title"] == "roti laana"  # priority word stripped
    assert res.slots["priority"] == "high"


def test_task_add_default_priority_med():
    res = r("naya task ghar saaf karna")
    assert res.intent == "task_add"
    assert res.slots["priority"] == "med"
    assert "ghar saaf" in res.slots["title"]


def test_ask_captures_query():
    res = r("yaad hai crm ka deadline kya tha")
    assert res.intent == "ask"
    assert res.slots["query"]


def test_journal_captures_text():
    res = r("journal aaj thoda thaka hua hu")
    assert res.intent == "journal"
    assert "thaka" in res.slots["text"]


def test_unknown_falls_back_to_chat_without_llm():
    res = r("aaj mausam accha hai yaar")
    assert res.intent == "chat"
    assert res.via == "fallback"


def test_intents_match_returns_none_on_miss():
    assert intents.match("xyz random gibberish foo") is None


# --- model-free handlers (use tmp_db fixture) ------------------------------

def test_handler_task_add_then_list():
    add_out = actions.dispatch(r("task add buy milk high"))
    assert "task #" in add_out
    list_out = actions.dispatch(r("task list"))
    assert "buy milk" in list_out


def test_handler_next_empty():
    assert "koi open task" in actions.dispatch(r("ab kya karu"))


def test_handler_mood_empty():
    assert "koi mood data" in actions.dispatch(r("mood"))


def test_handler_dash_no_projects():
    assert "koi project" in actions.dispatch(r("dashboard"))


def test_chat_dispatch_returns_none():
    assert actions.dispatch(router.RouterResult("chat", {}, "fallback")) is None
