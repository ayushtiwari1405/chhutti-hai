import json
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from chhutti.alerts import speech  # noqa: E402
from chhutti.handlers import api, extract, webhook  # noqa: E402
from chhutti.store import JsonStore  # noqa: E402
from chhutti.telegram import TelegramError  # noqa: E402
from chhutti.voice import Speaker  # noqa: E402

TODAY = date(2026, 12, 18)
TOKEN = "test-admin-token-123"


def order(**changes):
    return {
        "isSchoolOrder": True, "district": "Lucknow", "effectiveFrom": "2026-12-18",
        "effectiveTo": "2026-12-20", "exceptions": [], "note": None,
        "rules": [{"classes": "1-8", "action": "CLOSED", "start": None, "end": None}],
    } | changes


class MemoryOrders:
    """Mirrors aws_store.Orders. The real DynamoDB conditions are checked against AWS."""

    def __init__(self):
        self.items = {}

    def create(self, order_id, s3_key, source_url):
        self.items[order_id] = {"orderId": order_id, "s3Key": s3_key, "status": "UPLOADING", "version": 1,
                                "createdAt": "2026-12-18T00:00:00", "order": None}
        if source_url:
            self.items[order_id]["sourceUrl"] = source_url

    def get(self, order_id):
        item = self.items.get(order_id)
        return dict(item) if item else None

    def list(self, status=None):
        return [i for i in self.items.values() if status in (None, i["status"])]

    def by_district(self, district):
        return [i for i in self.items.values() if i.get("district") == district]

    def save_extraction(self, order_id, order, status):
        item = self.items[order_id]
        item.update(order=order, status=status, version=item["version"] + 1)

    def lock(self, order_id, version, now):
        item = self.items[order_id]
        if item["version"] != version or item.get("sendingUntil", 0) >= now:
            return False
        item["sendingUntil"] = now + 35
        return True

    def unlock(self, order_id):
        self.items[order_id].pop("sendingUntil", None)

    def start_follow_up(self, order_id, follow_up, status, order, corrected):
        item = self.items[order_id]
        item.update(followUp=json.loads(json.dumps(follow_up)), status=status, order=order,
                    corrected=corrected, version=item["version"] + 1)

    def save_follow_up(self, order_id, follow_up, delivered):
        self.items[order_id].update(followUp=json.loads(json.dumps(follow_up)), delivered=list(delivered))

    def mark_demo_sent(self, order_id):
        self.items[order_id]["demoSentAt"] = "now"

    def reject(self, order_id, now):
        if self.items[order_id]["status"] in ("APPROVED", "SENT", "WITHDRAWN"):
            return False
        self.items[order_id]["status"] = "REJECTED"
        return True

    def log(self):
        items = self.items

        class Log:
            def get(self, order_id):
                item = items[order_id]
                if item["status"] not in ("APPROVED", "SENT", "REJECTED", "WITHDRAWN"):
                    return None
                return {"status": item["status"], "order": item["order"], "delivered": item.get("delivered", [])}

            def put(self, order_id, record):
                items[order_id].update(record, district=record["order"]["district"])

        return Log()


class FakeS3:
    def generate_presigned_url(self, op, Params, ExpiresIn):
        return f"https://signed.test/{Params['Key']}"

    def generate_presigned_post(self, bucket, key, Fields, Conditions, ExpiresIn):
        return {"url": "https://bucket.test", "fields": Fields | {"key": key}, "conditions": Conditions}


class FakeTg:
    def __init__(self, fail=()):
        self.sent, self.fail = [], set(fail)
        self.voices, self.voice_fails = [], False

    def call(self, method, **params):
        if params.get("chat_id") in self.fail:
            raise TelegramError("blocked")
        self.sent.append((method, params))

    def send_voice(self, chat_id, audio):
        if self.voice_fails:
            raise TelegramError("no voice")
        self.voices.append(("upload", chat_id))
        return "file-1"

    def texts(self):
        return [p for method, p in self.sent if method == "sendMessage"]


class FakePolly:
    def __init__(self, fail=False):
        self.asked, self.fail = [], fail

    def synthesize_speech(self, **request):
        self.asked.append(request)
        if self.fail:
            raise RuntimeError("polly down")
        return {"AudioStream": Stream()}


class Stream:
    def read(self):
        return b"mp3"


class Deps:
    def __init__(self, tmp_path):
        self.orders, self.s3, self.bucket, self.tg = MemoryOrders(), FakeS3(), "b", FakeTg()
        self.store = JsonStore(tmp_path / "subs.json")
        self.store.set_subscribed("1", "Lucknow", True)
        self.store.set_subscribed("2", "Lucknow", True)
        self.store.set_lang("1", "hi")
        self.store.set_lang("2", "en")
        self.polly = FakePolly()

    def admin_token(self):
        return TOKEN

    def telegram(self):
        return self.tg

    def speaker(self, tg, text_for):
        return Speaker(self.polly, tg, text_for)

    def today(self):
        return TODAY

    def now(self):
        return 1000


@pytest.fixture
def deps(tmp_path):
    return Deps(tmp_path)


def call(deps, key, order_id=None, body=None, token=TOKEN, district=None):
    event = {
        "routeKey": key, "headers": {"x-admin-token": token} if token else {},
        "requestContext": {"domainName": "api.test"},
        "pathParameters": {"id": order_id, "d": district},
        "body": None if body is None else json.dumps(body),
    }
    response = api.route(event, deps)
    return response["statusCode"], json.loads(response["body"]), response["headers"]


def ready(deps, source=None):
    deps.orders.create("o1", "orders/o1.pdf", source)
    deps.orders.save_extraction("o1", order(), "PENDING_REVIEW")
    return "o1"


def approve(deps, order_id="o1", **body):
    return call(deps, "POST /orders/{id}/approve", order_id, {"order": order(), "version": 2} | body)


@pytest.mark.parametrize("key", sorted(set(api.ROUTES) - api.PUBLIC))
@pytest.mark.parametrize("token", [None, "", "wrong"])
def test_admin_routes_need_the_token(deps, key, token):
    assert call(deps, key, "o1", {}, token=token)[0] == 401


def test_upload_url_limits_type_size_and_link(deps):
    url = "POST /orders/upload-url"
    assert call(deps, url, body={"contentType": "text/html"})[0] == 400
    for bad in ("http://x.test/a", "javascript:alert(1)", "https://", 5):
        assert call(deps, url, body={"contentType": "application/pdf", "sourceUrl": bad})[0] == 400
    status, body, _ = call(deps, url, body={"contentType": "application/pdf"})
    assert status == 201
    assert ["content-length-range", 1, api.MAX_UPLOAD_BYTES] in body["upload"]["conditions"]
    assert deps.orders.items[body["orderId"]]["status"] == "UPLOADING"


def test_approve_sends_once_with_our_link(deps):
    ready(deps)
    status, body, _ = approve(deps, order=order(sourceUrl="https://evil.test"))
    assert (status, body["delivered"]) == (200, 2)
    assert "https://api.test/orders/o1/source" in deps.tg.sent[0][1]["text"]
    assert "evil" not in deps.tg.sent[0][1]["text"]
    assert approve(deps)[0] == 409
    assert len(deps.tg.sent) == 2


def test_partial_failure_is_retried(deps):
    ready(deps)
    deps.tg = FakeTg(fail={"2"})
    assert approve(deps)[1]["delivered"] == 1
    assert deps.orders.items["o1"]["status"] == "APPROVED"
    deps.tg = FakeTg()
    assert approve(deps)[1]["delivered"] == 1
    assert [p["chat_id"] for _, p in deps.tg.sent] == ["2"]


def test_stale_version_and_held_lock_are_refused(deps):
    ready(deps)
    assert approve(deps, version=1)[0] == 409
    assert deps.orders.lock("o1", 2, 1000)
    assert approve(deps)[0] == 409
    assert deps.tg.sent == []


def test_demo_send_is_labelled_and_stays_out_of_public_status(deps):
    ready(deps)
    old = order(effectiveFrom="2023-01-02", effectiveTo="2023-01-10")
    assert approve(deps, order=old)[0] == 409
    assert approve(deps, order=order(district=None), demo=True)[0] == 409
    assert call(deps, "GET /orders/{id}/source", "o1", token=None)[0] == 404
    assert approve(deps, order=old, demo=True)[1]["delivered"] == 2
    assert deps.tg.sent[0][1]["text"].startswith("🧪")
    status, _, headers = call(deps, "GET /orders/{id}/source", "o1", token=None)
    assert (status, headers["location"]) == (302, "https://signed.test/orders/o1.pdf")
    assert call(deps, "GET /districts/{d}/status", district="Lucknow", token=None)[1]["orders"] == []


def test_status_and_official_link(deps):
    ready(deps, "https://district.test/a.pdf")
    approve(deps)
    body = call(deps, "GET /districts/{d}/status", district="Lucknow", token=None)[1]
    assert body["orders"][0]["sourceUrl"] == "https://district.test/a.pdf"
    assert call(deps, "GET /orders/{id}/source", "o1", token=None)[2]["location"] == "https://district.test/a.pdf"


def test_preview_sends_nothing_and_blocks_blank_fields(deps):
    ready(deps)
    blank = extract.blank("x")
    body = call(deps, "POST /orders/{id}/preview", "o1", {"order": blank})[1]
    assert body["blockers"] and body["alerts"] == {}
    body = call(deps, "POST /orders/{id}/preview", "o1", {"order": order(district=["x"])})[1]
    assert body["blockers"] and body["subscribers"] == 0
    assert deps.tg.sent == []


def test_rejected_order_cannot_be_sent(deps):
    ready(deps)
    assert call(deps, "POST /orders/{id}/reject", "o1", {})[0] == 200
    assert approve(deps)[0] == 409
    assert approve(deps, demo=True)[0] == 409


class Body:
    def get_object(self, Bucket, Key):
        return {"Body": self}

    def read(self):
        return b"%PDF broken"


@pytest.mark.parametrize("model_id", ["", "some-model"])
def test_failed_reading_becomes_manual_entry(model_id):
    orders = MemoryOrders()
    orders.create("o1", "orders/o1.pdf", None)
    extract.process("orders/o1.pdf", orders=orders, s3=Body(), bucket="b", client_for=lambda m: None, model_id=model_id)
    assert orders.items["o1"]["status"] == "NEEDS_ATTENTION"
    assert orders.items["o1"]["order"]["warnings"][0].startswith("automatic reading unavailable")
    extract.process("orders/o1.pdf", orders=orders, s3=None, bucket="b", client_for=None, model_id=model_id)
    assert orders.items["o1"]["version"] == 2


def test_webhook_needs_the_secret(tmp_path):
    store, tg = JsonStore(tmp_path / "s.json"), FakeTg()
    update = {"message": {"chat": {"id": 7, "type": "private"}, "text": "/start"}}
    event = {"headers": {}, "body": json.dumps(update)}
    assert webhook.route(event, secret="s3cret", store=store, tg=tg)["statusCode"] == 401
    assert tg.sent == []
    event["headers"] = {"x-telegram-bot-api-secret-token": "s3cret"}
    assert webhook.route(event, secret="s3cret", store=store, tg=tg)["statusCode"] == 200
    assert tg.sent[0][0] == "sendMessage"
    event["body"] = "not json"
    assert webhook.route(event, secret="s3cret", store=store, tg=tg)["statusCode"] == 200


def test_districts_are_public(deps):
    body = call(deps, "GET /districts", token=None)[1]
    assert {"key": "Lucknow", "hi": "लखनऊ", "en": "Lucknow"} in body["districts"]


def test_web_text_matches_telegram_and_newest_order_is_first(deps):
    ready(deps)
    approve(deps, order=order(orderDate="2026-12-15"))
    message = deps.tg.sent[0][1]["text"]
    deps.orders.create("o2", "orders/o2.pdf", None)
    deps.orders.save_extraction("o2", order(), "PENDING_REVIEW")
    approve(deps, "o2", order=order(orderDate="2026-12-17"))
    found = call(deps, "GET /districts/{d}/status", district="Lucknow", token=None)[1]["orders"]
    assert [o["orderDate"] for o in found] == ["2026-12-17", "2026-12-15"]
    text = found[1]["text"]["hi"]  # subscribers default to Hindi
    for piece in (text["title"], text["dates"], *text["rules"]):
        assert piece in message


def sent(deps, **changes):
    ready(deps)
    approve(deps, order=order(**changes))
    deps.tg.sent.clear()


def follow(deps, kind, preview=False, **body):
    key = "POST /orders/{id}/follow-up" + ("/preview" if preview else "")
    body = {"kind": kind, "version": deps.orders.items["o1"]["version"]} | body
    return call(deps, key, "o1", body)


def public(deps):
    return call(deps, "GET /districts/{d}/status", district="Lucknow", token=None)[1]["orders"]


def test_withdraw_tells_everyone_who_got_it_and_is_final(deps):
    sent(deps)
    deps.store.set_subscribed("1", "Lucknow", False)  # moved away, still told
    seen = follow(deps, "WITHDRAW", preview=True)[1]
    assert seen["recipients"] == 2 and deps.tg.sent == []
    assert follow(deps, "WITHDRAW")[1]["delivered"] == 2
    hindi, english = (p["text"] for _, p in deps.tg.sent)
    assert hindi.startswith("❌ वापस लिया गया") and "Please ignore our earlier message" in english
    [entry] = public(deps)
    assert entry["withdrawn"] and entry["text"]["en"]["rules"] == [] and entry["text"]["en"]["title"] == ""
    assert follow(deps, "WITHDRAW")[0] == 409
    assert follow(deps, "CORRECT", order=order())[0] == 409
    assert approve(deps, version=deps.orders.items["o1"]["version"])[0] == 409
    assert approve(deps, version=deps.orders.items["o1"]["version"], demo=True)[0] == 409


def test_stopped_chats_get_nothing(deps):
    sent(deps)
    deps.store.forget("1")
    assert follow(deps, "WITHDRAW")[1]["delivered"] == 1


def test_correction_replaces_public_details_and_reaches_new_subscribers(deps):
    sent(deps)
    deps.store.set_lang("3", "en")
    deps.store.set_subscribed("3", "Lucknow", True)
    fixed = order(rules=[{"classes": "1-5", "action": "CLOSED", "start": None, "end": None}])
    assert follow(deps, "CORRECT", order=fixed)[1]["delivered"] == 3
    assert deps.tg.sent[1][1]["text"].startswith("✏️ Correction")
    [entry] = public(deps)
    assert entry["corrected"] and "1–5" in entry["text"]["en"]["rules"][0]
    assert follow(deps, "WITHDRAW")[1]["delivered"] == 3


@pytest.mark.parametrize("changes", [{"district": "Budaun"}, {"effectiveTo": "2026-01-01"}, {"rules": []}])
def test_bad_correction_is_refused(deps, changes):
    sent(deps)
    assert follow(deps, "CORRECT", order=order(**changes))[0] == 409
    assert deps.tg.sent == [] and not public(deps)[0]["corrected"]


def test_failed_follow_up_is_retried_as_recorded_and_can_be_withdrawn(deps):
    sent(deps)
    deps.tg = FakeTg(fail={"2"})
    fixed = order(effectiveTo="2026-12-19")
    assert follow(deps, "CORRECT", order=fixed)[1]["delivered"] == 1
    deps.tg = FakeTg()
    other = order(effectiveTo="2026-12-25")
    assert follow(deps, "CORRECT", preview=True, order=other)[1]["pending"]
    assert follow(deps, "CORRECT", order=other)[1]["delivered"] == 1
    assert [p["chat_id"] for _, p in deps.tg.sent] == ["2"] and "19 Dec" in deps.tg.sent[0][1]["text"]
    deps.tg = FakeTg(fail={"2"})
    follow(deps, "CORRECT", order=fixed)
    assert follow(deps, "WITHDRAW")[0] == 200
    assert follow(deps, "CORRECT", order=fixed)[0] == 409  # the withdrawal must be retried first


def test_test_follow_up_is_labelled_and_saves_nothing(deps):
    ready(deps)
    old = order(effectiveFrom="2023-01-02", effectiveTo="2023-01-10")
    for kind in ("WITHDRAW", "CORRECT"):
        assert follow(deps, kind, order=old, demo=True)[1]["delivered"] == 2
    assert all(p["text"].startswith("🧪") for _, p in deps.tg.sent)
    item = deps.orders.items["o1"]
    assert item["status"] == "PENDING_REVIEW" and not item.get("followUp") and public(deps) == []


def test_unsent_order_cannot_be_withdrawn(deps):
    ready(deps)
    assert follow(deps, "WITHDRAW")[0] == 409
    assert deps.tg.sent == []


def test_each_parent_gets_audio_in_their_language(deps):
    ready(deps)
    assert approve(deps)[1]["audioFailed"] == 0
    assert [r["LanguageCode"] for r in deps.polly.asked] == ["hi-IN", "en-IN"]
    assert deps.tg.voices == [("upload", "1"), ("upload", "2")]


def test_audio_is_made_once_per_language_and_the_upload_is_reused(deps):
    deps.store.set_lang("2", "hi")
    ready(deps)
    approve(deps)
    assert len(deps.polly.asked) == 1 and deps.tg.voices == [("upload", "1")]
    again = [p for method, p in deps.tg.sent if method == "sendVoice"]
    assert again == [{"chat_id": "2", "voice": "file-1", "disable_notification": True}]


@pytest.mark.parametrize("broken", ["polly", "upload"])
def test_audio_failure_never_affects_delivery(deps, broken):
    deps.store.set_lang("2", "hi")
    deps.polly.fail = broken == "polly"
    deps.tg.voice_fails = broken == "upload"
    ready(deps)
    status, body, _ = approve(deps)
    assert (status, body["delivered"], body["failed"], body["audioFailed"]) == (200, 2, [], 2)
    assert deps.orders.items["o1"]["status"] == "SENT"
    assert len(deps.polly.asked) == 1


def test_no_audio_when_the_text_failed(deps):
    deps.tg = FakeTg(fail={"1", "2"})
    ready(deps)
    approve(deps)
    assert deps.polly.asked == [] and deps.tg.voices == []


def test_withdrawals_are_spoken(deps):
    sent(deps)
    deps.polly.asked.clear()
    follow(deps, "WITHDRAW")
    assert "Please ignore our earlier message" in deps.polly.asked[1]["Text"]


@pytest.mark.parametrize("kind, lang, expected", [
    ("NEW", "en", "Lucknow: school holiday for Classes 1 to 8. 18 Dec to 20 Dec 2026. Classes 1 to 8: closed. "
                  "The official order link is in the message above."),
    ("WITHDRAW", "hi", "वापस लिया गया: लखनऊ: कक्षा 1 से 8 की छुट्टी. 18 दिसंबर से 20 दिसंबर 2026. "
                       "इस बारे में हमारा पिछला संदेश न मानें। अपने स्कूल से पूछ लें."),
])
def test_spoken_text_has_no_emoji_links_or_dashes(kind, lang, expected):
    assert speech(kind, order(sourceUrl="https://x.test/a"), lang) == expected


def test_spoken_test_send_says_so():
    assert speech("CORRECT", order(), "en", demo=True).startswith("This is a test. This is an old order. Correction")
