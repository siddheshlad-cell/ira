"""Slice-5: desktop parsers, snippet resolve, scoped pentest, routing.
Deterministic — no media/scan/clipboard side effects run."""
from ira.core import desktop, pentest, router, snippets


def r(text):
    return router.route(text, allow_llm=False)


# --- desktop parsers -------------------------------------------------------

def test_media_verb():
    assert desktop.media_verb("agla gaana") == "next"
    assert desktop.media_verb("gaana roko") == "pause"
    assert desktop.media_verb("gaana chala") == "play"
    assert desktop.media_verb("previous track") == "previous"
    assert desktop.media_verb("music") == "play-pause"


def test_vol_arg():
    assert desktop.vol_arg("volume badha") == ("delta", "+10%")
    assert desktop.vol_arg("awaaz kam kar") == ("delta", "-10%")
    assert desktop.vol_arg("mute karo") == ("mute", "toggle")
    assert desktop.vol_arg("volume 50") == ("set", "50%")


def test_bri_arg():
    assert desktop.bri_arg("brightness kam kar") == "10%-"
    assert desktop.bri_arg("brightness badha") == "10%+"


def test_clip_action():
    assert desktop.clip_action("copy karo") == "copy"
    assert desktop.clip_action("paste karo") == "paste"
    assert desktop.clip_action("clipboard padho") == "read"


def test_parse_meminfo():
    txt = "MemTotal:        2048000 kB\nMemAvailable:     512000 kB\n"
    assert desktop.parse_meminfo(txt) == (2000, 500)


# --- snippets --------------------------------------------------------------

def test_snippet_resolve():
    table = {"signature": "Regards", "email": "x@y"}
    assert snippets.resolve("signature daal", table) == "Regards"
    assert snippets.resolve("mera email type kar", table) == "x@y"
    assert snippets.resolve("xyz", table) is None


# --- scoped pentest (authorization is the safety boundary) -----------------

def test_host_of():
    assert pentest.host_of("https://bacrm.shreenm.com/api") == "bacrm.shreenm.com"
    assert pentest.host_of("localhost:8000") == "localhost"


def test_authorize_only_own_targets():
    assert pentest.authorize("bacrm.shreenm.com")
    assert pentest.authorize("127.0.0.1")
    assert not pentest.authorize("google.com")
    assert not pentest.authorize("evil.example.com")


def test_parse_scan():
    assert pentest.parse_scan("nmap chala bacrm.shreenm.com pe") == (
        "nmap", "bacrm.shreenm.com")


def test_resolve_scan_blocks_unauthorized_and_unknown_tools():
    assert pentest.resolve_scan("nmap", "bacrm.shreenm.com") == [
        "nmap", "-T4", "-F", "bacrm.shreenm.com"]
    assert pentest.resolve_scan("nmap", "google.com") is None       # not own
    assert pentest.resolve_scan("hydra", "localhost") is None       # not allowed


def test_scan_refuses_unauthorized_without_running():
    out = pentest.scan("nmap chala google.com pe")
    assert "authorized nahi" in out


# --- routing ---------------------------------------------------------------

def test_slice5_routing():
    cases = {
        "agla gaana chala": "media",
        "volume badha": "volume",
        "brightness kam kar": "brightness",
        "clipboard padho": "clipboard",
        "system status batao": "status",
        "ollama band kar": "ollama_stop",
        "signature daal": "snippet",
    }
    for text, intent in cases.items():
        assert r(text).intent == intent, text


def test_scan_routing_is_confirmed():
    res = r("nmap chala bacrm.shreenm.com pe")
    assert res.intent == "scan" and res.needs_confirm


def test_media_beats_app_open_for_chalu():
    assert r("gaana chalu kar").intent == "media"
