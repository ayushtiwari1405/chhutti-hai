"""Minimal Telegram Bot API client."""

import json
import urllib.error
import urllib.request


class TelegramError(Exception):
    """Never contains the request URL, which includes the bot token."""


class Telegram:
    def __init__(self, token: str):
        self._base = f"https://api.telegram.org/bot{token}/"

    def poll(self, offset: int, wait: int = 30):
        return self.call(
            "getUpdates", _socket_timeout=wait + 10,
            offset=offset, timeout=wait, allowed_updates=["message", "callback_query"],
        )

    def call(self, method: str, _socket_timeout: float = 15, **params):
        request = urllib.request.Request(
            self._base + method,
            data=json.dumps(params).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=_socket_timeout) as response:
                return json.load(response)["result"]
        except urllib.error.HTTPError as error:
            try:
                detail = json.load(error).get("description", "")
            except ValueError:
                detail = ""
            raise TelegramError(f"{method}: HTTP {error.code} {detail}".rstrip()) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            raise TelegramError(f"{method}: {type(error).__name__}") from None
