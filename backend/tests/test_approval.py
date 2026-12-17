import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from chhutti import approval as ap  # noqa: E402
from chhutti.alerts import render  # noqa: E402
from chhutti.store import JsonStore  # noqa: E402
from chhutti.telegram import TelegramError  # noqa: E402

TODAY = date(2026, 12, 17)


def rule(action="TIMING_CHANGE", classes="1-8", start="10:00", end="14:00"):
    return {"classes": classes, "action": action, "start": start, "end": end}


def order(**changes):
    return {
        "isSchoolOrder": True, "district": "Lucknow",
        "effectiveFrom": "2026-12-18", "effectiveTo": "2026-12-20",
        "rules": [rule()], "exceptions": [], "note": None,
        "sourceUrl": "https://example.test/order.pdf",
    } | changes


# --- message text


def test_english_timing_alert():
    assert render(order(), "en") == (
        "🏫 Lucknow: school timings changed\n18 Dec to 20 Dec 2026\n\n"
        "• Classes 1–8: school runs 10:00 AM to 2:00 PM\n\n"
        "Official order: https://example.test/order.pdf"
    )


def test_hindi_timing_alert():
    assert render(order(), "hi") == (
        "🏫 लखनऊ: स्कूल का समय बदला\n18 दिसंबर से 20 दिसंबर 2026\n\n"
        "• कक्षा 1–8: स्कूल सुबह 10:00 से दोपहर 2:00 बजे तक\n\n"
        "सरकारी आदेश: https://example.test/order.pdf"
    )


@pytest.mark.parametrize(
    "rules, lang, expected",
    [
        ([rule("CLOSED", "9-12", None, None)], "en", ["school holiday for Classes 9–12", "• Classes 9–12: closed"]),
        ([rule("CLOSED", "Nursery-12", None, None)], "hi", ["नर्सरी से कक्षा 12 की छुट्टी"]),
        ([rule("ONLINE", "9-12", None, None)], "en", ["classes moving online", "• Classes 9–12: classes online"]),
        ([rule("CLOSED", "up to 8", None, None), rule("ONLINE", "9-12", "10:00", "15:00")], "en",
         ["school update", "• Classes up to 8: closed", "online where possible, otherwise school runs 10:00 AM to 3:00 PM"]),
        ([rule("CLOSED", "up to 8", None, None), rule("ONLINE", "9-12", "10:00", "15:00")], "hi",
         ["• कक्षा 8 तक: छुट्टी", "नहीं तो स्कूल सुबह 10:00 से दोपहर 3:00 बजे तक"]),
    ],
)
def test_each_action(rules, lang, expected):
    text = render(order(rules=rules), lang)
    for part in expected:
        assert part in text


@pytest.mark.parametrize(
    "start, end, expected",
    [
        ("2026-12-18", "2026-12-18", "\n18 Dec 2026\n"),
        ("2026-12-28", "2027-01-05", "28 Dec 2026 to 5 Jan 2027"),
        (None, "2026-12-27", "Until 27 Dec 2026"),
        ("2026-12-19", None, "From 19 Dec 2026, until further orders"),
    ],
)
def test_dates(start, end, expected):
    assert expected in render(order(effectiveFrom=start, effectiveTo=end), "en")


def test_note_and_demo_banner():
    text = render(order(note={"en": "Council schools stay shut.", "hi": "परिषदीय स्कूल बंद रहेंगे।"}), "hi", demo=True)
    assert text.startswith("🧪 टेस्ट: यह पुराना आदेश है")
    assert "⚠️ परिषदीय स्कूल बंद रहेंगे।" in text


# --- safety checks


@pytest.mark.parametrize(
    "changes",
    [
        {"isSchoolOrder": False},
        {"rules": []},
        {"district": None},
        {"district": "Atlantis"},
        {"effectiveFrom": "2026-02-31"},
        {"effectiveTo": "soon"},
        {"effectiveFrom": "2026-12-25"},
        {"effectiveFrom": None, "effectiveTo": None},
        {"rules": [rule(start=None)]},
        {"rules": [rule(end="25:99")]},
        {"exceptions": None},
    ],
)
def test_invalid_orders_are_blocked_even_in_demo(changes):
    assert ap.blockers(order(**changes), TODAY)
    assert ap.blockers(order(**changes), TODAY, demo=True)


@pytest.mark.parametrize(
    "start, end, blocked",
    [
        ("2026-12-10", "2026-12-16", True),   # ended yesterday
        ("2026-12-10", "2026-12-17", False),  # ends today
        (None, "2026-12-16", True),
        (None, "2026-12-27", False),
        ("2026-11-16", None, True),           # open-ended, 31 days old
        ("2026-11-17", None, False),          # open-ended, 30 days old
        ("2023-04-19", None, True),           # the summer timing order
    ],
)
def test_expiry(start, end, blocked):
    o = order(effectiveFrom=start, effectiveTo=end)
    assert bool(ap.blockers(o, TODAY)) is blocked
    assert ap.blockers(o, TODAY, demo=True) == []


# --- sending


class FakeTelegram:
    def __init__(self, failing=()):
        self.sent = {}
        self.failing = set(failing)

    def call(self, method, *, chat_id, text):
        assert method == "sendMessage"
        if chat_id in self.failing:
            raise TelegramError("sendMessage: HTTP 403 bot was blocked by the user")
        self.sent[chat_id] = text


@pytest.fixture
def env(tmp_path):
    store = JsonStore(tmp_path / "subs.json")
    for chat, lang, district in [("1", "hi", "Lucknow"), ("2", "en", "Lucknow"), ("3", "en", "Budaun")]:
        store.set_lang(chat, lang)
        store.set_subscribed(chat, district, True)
    return {"store": store, "log": ap.OrderLog(tmp_path / "orders.json"), "today": TODAY}


def test_sends_only_to_the_district_in_each_language(env):
    tg = FakeTelegram()
    delivered, failed = ap.send("o1", order(), tg=tg, **env)
    assert delivered == ["1", "2"] and failed == []
    assert "लखनऊ" in tg.sent["1"] and "Lucknow" in tg.sent["2"] and "3" not in tg.sent


def test_double_send_is_refused_across_restarts(env):
    ap.send("o1", order(), tg=FakeTelegram(), **env)
    env["log"] = ap.OrderLog(env["log"].path)
    tg = FakeTelegram()
    with pytest.raises(ap.Refused, match="already been sent"):
        ap.send("o1", order(), tg=tg, **env)
    assert tg.sent == {}


def test_partial_failure_retries_only_the_rest(env):
    delivered, failed = ap.send("o1", order(), tg=FakeTelegram(failing={"2"}), **env)
    assert delivered == ["1"] and [c for c, _ in failed] == ["2"]
    tg = FakeTelegram()
    assert ap.send("o1", order(), tg=tg, **env) == (["2"], [])
    assert list(tg.sent) == ["2"]


def test_order_cannot_change_between_partial_send_and_retry(env):
    ap.send("o1", order(), tg=FakeTelegram(failing={"2"}), **env)
    with pytest.raises(ap.Refused, match="partly sent"):
        ap.send("o1", order(effectiveTo="2026-12-25"), tg=FakeTelegram(), **env)


def test_rejected_order_is_refused(env):
    env["log"].put("o1", {"status": "REJECTED", "order": order(), "delivered": []})
    with pytest.raises(ap.Refused, match="rejected"):
        ap.send("o1", order(), tg=FakeTelegram(), **env)


def test_no_subscribers(env):
    with pytest.raises(ap.Refused, match="nobody is subscribed"):
        ap.send("o1", order(district="Gorakhpur"), tg=FakeTelegram(), **env)


def test_exception_needs_a_note_or_explicit_waiver(env):
    o = order(exceptions=["council schools stay closed"])
    with pytest.raises(ap.Refused, match="no note"):
        ap.send("o1", o, tg=FakeTelegram(), **env)
    assert ap.send("o1", o, tg=FakeTelegram(), no_note_needed=True, **env)[1] == []


@pytest.mark.parametrize("note", [{"en": "only english", "hi": " "}, {"en": "x"}, "text"])
def test_note_needs_both_languages(env, note):
    with pytest.raises(ap.Refused, match="both Hindi and English"):
        ap.send("o1", order(exceptions=["x"], note=note), tg=FakeTelegram(), **env)


def test_missing_date_needs_confirmation(env):
    o = order(effectiveFrom=None)
    with pytest.raises(ap.Refused, match="not been confirmed"):
        ap.send("o1", o, tg=FakeTelegram(), **env)
    assert ap.send("o1", o, tg=FakeTelegram(), dates_confirmed=True, **env)[1] == []


def test_expired_order_is_refused_by_send_itself(env):
    tg = FakeTelegram()
    with pytest.raises(ap.Refused, match="expired"):
        ap.send("o1", order(effectiveFrom="2023-01-02", effectiveTo="2023-01-10"), tg=tg, **env)
    assert tg.sent == {}


def test_demo_is_marked_repeatable_and_leaves_no_record(env):
    for _ in range(2):
        tg = FakeTelegram()
        ap.send("o1", order(), tg=tg, demo=True, **env)
        assert tg.sent["2"].startswith("🧪 TEST")
    assert env["log"].get("o1") is None
