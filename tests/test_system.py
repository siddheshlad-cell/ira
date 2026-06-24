"""Slice-1 L2: confirm parser, app allowlist resolve, dictation transform,
and app_open/dictate routing. All deterministic — no mic, no Ollama."""
from ira.core import apps, confirm, intents, system
from ira.core import router
from ira.voice import typing as vtype


def r(text):
    return router.route(text, allow_llm=False)


# --- confirm-by-voice parser ----------------------------------------------

def test_confirm_yes():
    assert confirm.is_yes("haan kar do")
    assert confirm.is_yes("theek hai")
    assert confirm.is_yes("yes")


def test_confirm_negation_is_not_yes():
    assert not confirm.is_yes("nahi")
    assert not confirm.is_yes("haan nahi pata")  # any 'no' token blocks yes
    assert not confirm.is_yes("")


def test_confirm_no():
    assert confirm.is_no("ruk")
    assert confirm.is_no("cancel kar")
    assert not confirm.is_no("haan")


# --- app allowlist resolution (explicit dict — no filesystem) -------------

def test_resolve_exact_and_substring():
    table = {"browser": "firefox", "code": "code", "terminal": "konsole"}
    assert apps.resolve("browser", table) == "firefox"
    assert apps.resolve("code editor", table) == "code"   # substring match
    assert apps.resolve("xyz", table) is None
    assert apps.resolve("", table) is None


# --- dictation punctuation transform --------------------------------------

def test_transform_punctuation():
    assert vtype.transform("hello comma world") == "hello, world"
    assert "\n" in vtype.transform("line ek nayi line line do")
    assert vtype.transform("ek full stop") == "ek."


# --- routing --------------------------------------------------------------

def test_app_open_captures_app():
    res = r("browser kholo")
    assert res.intent == "app_open"
    assert res.slots["app"] == "browser"


def test_dictate_classifies():
    assert r("dictation chalu kar").intent in {"dictate", "app_open"}
    assert r("dictate").intent == "dictate"


def test_app_open_does_not_grab_task_add():
    assert r("task add roti laana").intent == "task_add"


# --- system power: routing + confirm gating (no execution) ----------------

def test_power_intents_classify():
    cases = {
        "screen lock karo": "lock",
        "suspend kar do": "suspend",
        "reboot karo": "reboot",
        "restart computer": "reboot",
        "shutdown karo": "shutdown",
        "logout karo": "logout",
    }
    for text, intent in cases.items():
        assert r(text).intent == intent, text


def test_app_kill_captures_app():
    res = r("chrome band karo")
    assert res.intent == "app_kill"
    assert res.slots["app"] == "chrome"


def test_risky_actions_need_confirm():
    for text in ("shutdown karo", "reboot karo", "logout karo",
                 "suspend kar do", "chrome band karo"):
        assert r(text).needs_confirm, text


def test_lock_is_not_confirm_gated():
    assert not r("screen lock karo").needs_confirm


def test_power_action_map_complete():
    for a in ("lock", "suspend", "reboot", "shutdown", "logout"):
        assert system._ACTIONS.get(a), a


def test_kill_target_resolution():
    table = {"browser": "firefox", "code": "code"}
    assert system._target("browser", table) == "firefox"
    assert system._target("foobar", table) == "foobar"   # literal fallback
    assert system._target("", table) is None
