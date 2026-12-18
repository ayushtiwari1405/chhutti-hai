"""Minimal Gemini API client (Interactions API) on urllib. The key goes in a header, never the URL."""

import json
import urllib.error
import urllib.request

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


class GeminiError(Exception):
    pass


class Gemini:
    def __init__(self, api_key: str, timeout: float = 90):
        self._key, self._timeout = api_key, timeout

    def create(self, body: dict) -> dict:
        request = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={
            "content-type": "application/json", "x-goog-api-key": self._key, "api-revision": "2026-05-20",
        })
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            try:
                detail = json.load(error)["error"]["message"]
            except (ValueError, KeyError, TypeError):
                detail = ""
            raise GeminiError(f"HTTP {error.code} {detail}".rstrip()) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            raise GeminiError(type(error).__name__) from None


def output_text(response: dict) -> str:
    """The model's text, from either response layout the docs show."""
    blocks = list(response.get("outputs") or [])
    for step in response.get("steps") or []:
        if step.get("type") == "model_output":
            blocks += step.get("content") or []
    return "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
