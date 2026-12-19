import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from chhutti import approval, forward  # noqa: E402
from chhutti.bot import handle  # noqa: E402
from chhutti.store import JsonStore  # noqa: E402
from chhutti.texts import TEXTS  # noqa: E402


@pytest.mark.parametrize("text, expected", [
    ("कल लखनऊ में स्कूल बंद", ["Lucknow"]),
    ("लखनउ के सभी स्कूल", ["Lucknow"]),
    ("बदायूँ में छुट्टी", ["Budaun"]),
    ("बदायूं में छुट्टी", ["Budaun"]),
    ("Schools shut in LUCKNOW and Badaun!", ["Lucknow", "Budaun"]),
    ("Kanpur schools closed", ["Kanpur Nagar"]),
    ("Kanpur Dehat schools closed", []),
    ("कानपुर देहात में छुट्टी", []),
    ("Lucknowi kebabs", []),
    ("Agra schools closed", []),
])
def test_districts_in(text, expected):
    assert forward.districts_in(text) == expected


def item(status="SENT", end="2999-01-05", issued="2999-01-01", classes="1-8"):
    order = {
        "isSchoolOrder": True, "district": "Lucknow", "orderDate": issued, "effectiveFrom": "2999-01-02",
        "effectiveTo": end, "exceptions": [], "sourceUrl": "https://example.gov.in/a.pdf",
        "rules": [{"classes": classes, "action": "CLOSED", "start": None, "end": None}],
    }
    return {"status": status, "order": order, "createdAt": issued}


class Orders:
    def __init__(self, *items):
        self.items = list(items)

    def by_district(self, district):
        return [i for i in self.items if i["order"]["district"] == district]


TODAY = date(2999, 1, 2)


def reply(text="Lucknow", orders=(), followed=frozenset()):
    return forward.reply_for(text, set(followed), "en", Orders(*orders), TODAY)


def test_order_in_force_is_quoted_with_its_link_and_no_verdict():
    text = reply("SECRET 98765 Lucknow", [item()])
    assert "Classes 1–8" in text and "https://example.gov.in/a.pdf" in text
    assert TEXTS["en"]["fwd_footer"] in text
    assert "SECRET" not in text and "98765" not in text


@pytest.mark.parametrize("old", [item(end="2000-01-01"), item(status="PENDING_REVIEW"), item(status="REJECTED")])
def test_expired_or_unsent_orders_are_not_shown(old):
    text = reply(orders=[old])
    assert "no approved order" in text and "example.gov.in" not in text


def test_withdrawn_order_repeats_none_of_its_content():
    text = reply(orders=[item(status="WITHDRAWN")])
    assert "withdrawn" in text and "Classes" not in text and "example.gov.in" not in text


def test_newest_first():
    found = approval.in_force([item(issued="2998-12-01"), item(issued="2999-01-01")], TODAY)
    assert [i["order"]["orderDate"] for i in found] == ["2999-01-01", "2998-12-01"]


def test_followed_districts_are_used_and_said_so():
    text = reply("no school tomorrow", [item()], followed={"Lucknow"})
    assert text.startswith(TEXTS["en"]["fwd_followed"]) and "Classes 1–8" in text


def test_nothing_to_go_on():
    assert reply("no school tomorrow") == TEXTS["en"]["fwd_pick"]


def test_long_reply_is_cut_at_a_whole_order():
    text = reply(orders=[item() for _ in range(60)])
    assert len(text) <= forward.MAX_REPLY
    assert TEXTS["en"]["fwd_more"] in text and text.endswith(TEXTS["en"]["fwd_footer"])


class Telegram:
    def __init__(self):
        self.sent = []

    def call(self, method, **params):
        self.sent.append(params["text"])


def send(tmp_path, orders, lang="en", **message):
    store, tg = JsonStore(tmp_path / "subs.json"), Telegram()
    if lang:
        store.set_lang("42", lang)
    handle({"message": {"chat": {"id": 42, "type": "private"}, **message}}, store, tg, orders)
    return tg.sent[-1]


def test_bot_checks_text_and_captions(tmp_path):
    assert "Classes 1–8" in send(tmp_path, Orders(item()), text="Lucknow")
    assert "Classes 1–8" in send(tmp_path, Orders(item()), photo=[], caption="Lucknow")


def test_bot_asks_for_text(tmp_path):
    assert send(tmp_path, Orders(), voice={}) == TEXTS["en"]["fwd_send_text"]


@pytest.mark.parametrize("command", ["/help", "/nonsense Lucknow"])
def test_commands_still_get_help(tmp_path, command):
    assert send(tmp_path, Orders(item()), text=command) == TEXTS["en"]["help"]


def test_new_chat_is_asked_for_a_language_first(tmp_path):
    assert "Choose your language" in send(tmp_path, Orders(item()), lang=None, text="Lucknow")


def test_failed_lookup_is_reported_without_logging_the_message(tmp_path, capsys):
    class Broken:
        def by_district(self, district):
            raise RuntimeError("Lucknow SECRET")

    assert send(tmp_path, Broken(), text="Lucknow SECRET") == TEXTS["en"]["fwd_error"]
    assert "SECRET" not in capsys.readouterr().out
