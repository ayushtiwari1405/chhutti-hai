import io
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from chhutti.bot import handle  # noqa: E402
from chhutti.store import JsonStore  # noqa: E402
from chhutti.telegram import Telegram, TelegramError  # noqa: E402


class FakeTelegram:
    def __init__(self):
        self.calls = []

    def call(self, method, **params):
        self.calls.append((method, params))

    def last(self, method):
        return next(p for m, p in reversed(self.calls) if m == method)


@pytest.fixture
def store(tmp_path):
    return JsonStore(tmp_path / "subs.json")


@pytest.fixture
def tg():
    return FakeTelegram()


def say(text, store, tg, chat_type="private"):
    handle({"message": {"chat": {"id": 42, "type": chat_type}, "text": text}}, store, tg)


def tap(data, store, tg, chat_id=42):
    message = {"message_id": 7, "chat": {"id": chat_id, "type": "private"}}
    handle({"callback_query": {"id": "q", "data": data, "message": message}}, store, tg)


def labels(markup):
    return [b["text"] for row in markup["inline_keyboard"] for b in row]


def test_start_asks_for_language(store, tg):
    say("/start", store, tg)
    assert labels(tg.last("sendMessage")["reply_markup"]) == ["हिंदी", "English"]


@pytest.mark.parametrize("lang, first", [("en", "Lucknow"), ("hi", "लखनऊ")])
def test_language_opens_districts(store, tg, lang, first):
    tap(f"lang:{lang}", store, tg)
    assert store.get_lang("42") == lang
    assert labels(tg.last("editMessageText")["reply_markup"])[0] == first


def test_toggle_several_on_and_one_off(store, tg):
    tap("lang:en", store, tg)
    tap("d:Lucknow", store, tg)
    tap("d:Gorakhpur", store, tg)
    assert store.districts_for("42") == {"Lucknow", "Gorakhpur"}
    assert "✅ Lucknow" in labels(tg.last("editMessageText")["reply_markup"])
    tap("d:Lucknow", store, tg)
    assert store.subscribers("Lucknow") == []
    assert store.subscribers("Gorakhpur") == ["42"]


def test_done_shows_summary(store, tg):
    for data in ["lang:en", "d:Gorakhpur", "d:Lucknow", "done"]:
        tap(data, store, tg)
    assert tg.last("editMessageText")["text"].startswith("You'll get school alerts for Lucknow and Gorakhpur.")


def test_done_with_nothing_selected(store, tg):
    tap("lang:en", store, tg)
    tap("done", store, tg)
    assert tg.last("answerCallbackQuery")["text"] == "Pick at least one district"


@pytest.mark.parametrize("data", ["d:Atlantis", "lang:xx", "garbage", ""])
def test_unknown_button_is_answered_and_changes_nothing(store, tg, data):
    store.set_lang("42", "en")
    tap(data, store, tg)
    assert tg.calls == [("answerCallbackQuery", {"callback_query_id": "q"})]
    assert store.get_lang("42") == "en" and store.districts_for("42") == set()


def test_district_tap_before_language_stores_nothing(store, tg):
    tap("d:Lucknow", store, tg)
    assert store.subscribers("Lucknow") == []


def test_districts_command_before_language_asks_for_language(store, tg):
    say("/districts", store, tg)
    assert labels(tg.last("sendMessage")["reply_markup"]) == ["हिंदी", "English"]


def test_start_again_keeps_subscriptions(store, tg):
    tap("lang:en", store, tg)
    tap("d:Budaun", store, tg)
    say("/start", store, tg)
    tap("lang:en", store, tg)
    assert "✅ Budaun" in labels(tg.last("editMessageText")["reply_markup"])


def test_language_command(store, tg):
    store.set_lang("42", "en")
    say("/language", store, tg)
    assert labels(tg.last("sendMessage")["reply_markup"]) == ["हिंदी", "English"]


def test_other_text_gets_help(store, tg):
    store.set_lang("42", "en")
    say("is school closed?", store, tg)
    assert "/districts" in tg.last("sendMessage")["text"]


def test_stop_deletes_only_this_chat(store, tg):
    for chat in (42, 99):
        tap("lang:en", store, tg, chat)
        tap("d:Lucknow", store, tg, chat)
    say("/stop", store, tg)
    assert store.get_lang("42") is None
    assert store.subscribers("Lucknow") == ["99"]


def test_group_chat_stores_nothing(store, tg):
    say("/start", store, tg, chat_type="group")
    assert "message me directly" in tg.last("sendMessage")["text"]
    assert not store.path.exists()


def test_store_survives_restart(store, tg):
    tap("lang:hi", store, tg)
    tap("d:Kanpur Nagar", store, tg)
    reloaded = JsonStore(store.path)
    assert reloaded.get_lang("42") == "hi"
    assert reloaded.subscribers("Kanpur Nagar") == ["42"]


@pytest.mark.parametrize(
    "failure",
    [urllib.error.URLError("boom SECRET"), urllib.error.HTTPError("https://x/botSECRET/getMe", 401, "no", {}, io.BytesIO(b"{}"))],
)
def test_errors_never_contain_the_token(monkeypatch, failure):
    def fail(*args, **kwargs):
        raise failure

    monkeypatch.setattr(urllib.request, "urlopen", fail)
    with pytest.raises(TelegramError) as caught:
        Telegram("SECRET").call("getMe")
    assert "SECRET" not in str(caught.value)
    assert caught.value.__cause__ is None and caught.value.__suppress_context__
