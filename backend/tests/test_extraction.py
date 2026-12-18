import json
from types import SimpleNamespace
import io
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from chhutti import extraction as ex, gemini  # noqa: E402


def pdf(pages=1):
    images = [Image.new("RGB", (827, 1169), "white") for _ in range(pages)]
    buf = io.BytesIO()
    images[0].save(buf, "PDF", save_all=True, append_images=images[1:])
    return buf.getvalue()


def order(**changes):
    base = {
        "isSchoolOrder": True,
        "district": "Lucknow",
        "effectiveFrom": "2023-01-02",
        "effectiveTo": "2023-01-10",
        "rules": [{"classes": "1-8", "action": "TIMING_CHANGE", "start": "10:00", "end": "14:00"}],
    }
    return base | changes


def rule(**changes):
    return [{"classes": "1-8", "action": "CLOSED", "start": None, "end": None} | changes]


def test_complete_order_goes_to_review():
    assert ex.status_for(order()) == "PENDING_REVIEW"


@pytest.mark.parametrize(
    "changes",
    [
        {"isSchoolOrder": False},
        {"isSchoolOrder": "true"},
        {"district": None},
        {"district": "  "},
        {"effectiveFrom": None},
        {"effectiveTo": None},
        {"effectiveFrom": "2023-02-31"},
        {"effectiveFrom": "02/01/2023"},
        {"effectiveFrom": "2023-01-11"},
        {"rules": []},
        {"rules": None},
        {"rules": ["closed"]},
        {"rules": rule(classes="")},
        {"rules": rule(action="PARTY")},
        {"rules": rule(action="TIMING_CHANGE")},
        {"rules": rule(action="ONLINE", start="25:00")},
    ],
)
def test_bad_orders_need_attention(changes):
    assert ex.status_for(order(**changes)) == "NEEDS_ATTENTION"


def test_scanned_pdf_becomes_one_jpeg_per_page():
    images, total = ex.to_images(pdf(pages=3))
    assert total == len(images) == 3
    for data in images:
        img = Image.open(io.BytesIO(data))
        assert img.format == "JPEG" and max(img.size) <= ex.MAX_EDGE_PX


def test_large_photo_is_downscaled():
    buf = io.BytesIO()
    Image.new("RGBA", (5000, 3000)).save(buf, "PNG")
    images, total = ex.to_images(buf.getvalue())
    assert total == 1
    assert max(Image.open(io.BytesIO(images[0])).size) == ex.MAX_EDGE_PX


class FakeClient:
    def __init__(self, response):
        self.response = response

    def converse(self, **kwargs):
        return self.response


def test_extract_returns_tool_input():
    client = FakeClient({"output": {"message": {"content": [{"toolUse": {"input": order()}}]}}})
    data = pdf()
    assert ex.extract(data, client, "fake") == order()


@pytest.mark.parametrize(
    "response",
    [
        {"output": {"message": {"content": [{"text": "schools are closed"}]}}},
        {"stopReason": "max_tokens", "output": {"message": {"content": []}}},
    ],
)
def test_extract_rejects_unusable_output(response):
    data = pdf()
    with pytest.raises(ValueError):
        ex.extract(data, FakeClient(response), "fake")


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1-8", (1, 8)),
        ("01 to 08", (1, 8)),
        ("Classes 1\u20138", (1, 8)),
        ("09-12", (9, 12)),
        ("up to 08", (None, 8)),
        ("upto class 8", (None, 8)),
        ("Up to Class 12", (None, 12)),
        ("Nursery-12", (0, 12)),
        ("nursery to 12", (0, 12)),
        ("8", ("8",)),
        ("all", ("all",)),
    ],
)
def test_class_range(text, expected):
    assert ex.class_range(text) == expected


class FakeClaude:
    def __init__(self, stop_reason="end_turn", text="{}"):
        self.beta = self.messages = self
        self.response = SimpleNamespace(stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)])

    def create(self, **request):
        self.request = request
        return self.response


def test_claude_ids_use_the_claude_api():
    client = FakeClaude(text=json.dumps(order()))
    image = io.BytesIO()
    Image.new("RGB", (10, 10)).save(image, "PNG")
    assert ex.extract(image.getvalue(), client, "claude-opus-5-5") == order()
    assert client.request["output_config"]["format"]["schema"] is ex.SCHEMA
    assert client.request["messages"][0]["content"][0]["source"]["media_type"] == "image/jpeg"


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_claude_stopping_early_is_an_error(stop_reason):
    image = io.BytesIO()
    Image.new("RGB", (10, 10)).save(image, "PNG")
    with pytest.raises(ValueError):
        ex.extract(image.getvalue(), FakeClaude(stop_reason), "claude-opus-5-5")


class FakeGemini:
    def __init__(self, response):
        self.response = response

    def create(self, body):
        self.body = body
        return self.response


@pytest.mark.parametrize("layout", ["outputs", "steps"])
def test_gemini_ids_use_the_gemini_api(layout):
    block = {"type": "text", "text": json.dumps(order())}
    response = {"outputs": [block]} if layout == "outputs" else {"steps": [{"type": "model_output", "content": [block]}]}
    client = FakeGemini(response)
    image = io.BytesIO()
    Image.new("RGB", (10, 10)).save(image, "PNG")
    assert ex.extract(image.getvalue(), client, "gemini-3.8-flash") == order()
    assert client.body["input"][0]["mime_type"] == "image/jpeg"


@pytest.mark.parametrize("response", [{}, {"outputs": [{"type": "text", "text": "[1]"}]}])
def test_gemini_without_an_object_is_an_error(response):
    image = io.BytesIO()
    Image.new("RGB", (10, 10)).save(image, "PNG")
    with pytest.raises(ValueError):
        ex.extract(image.getvalue(), FakeGemini(response), "gemini-3.8-flash")


@pytest.mark.parametrize("status, calls", [(503, 3), (400, 1)])
def test_gemini_retries_only_when_busy(monkeypatch, status, calls):
    seen = []
    client = gemini.Gemini("key")
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)

    def fail(body):
        seen.append(body)
        raise gemini.GeminiError("no", status)

    monkeypatch.setattr(client, "_send", fail)
    with pytest.raises(gemini.GeminiError):
        client.create({})
    assert len(seen) == calls
