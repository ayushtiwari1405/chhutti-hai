"""Minimal Telegram Bot API client."""

import json
import urllib.error
import urllib.request
import uuid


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
        return self._open(method, json.dumps(params).encode(), "application/json", _socket_timeout)

    def send_voice(self, chat_id: str, audio: bytes) -> str | None:
        """Upload an MP3 as a silent voice message. Returns a file ID that can be sent again."""
        boundary = uuid.uuid4().hex
        body = b"".join(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
            for name, value in (("chat_id", chat_id), ("disable_notification", "true"))
        )
        body += (
            f'--{boundary}\r\nContent-Disposition: form-data; name="voice"; filename="alert.mp3"\r\n'
            "Content-Type: audio/mpeg\r\n\r\n"
        ).encode() + audio + f"\r\n--{boundary}--\r\n".encode()
        result = self._open("sendVoice", body, f"multipart/form-data; boundary={boundary}", 10)
        return (result.get("voice") or result.get("audio") or {}).get("file_id")

    def _open(self, method: str, data: bytes, content_type: str, timeout: float):
        request = urllib.request.Request(self._base + method, data=data, headers={"Content-Type": content_type})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)["result"]
        except urllib.error.HTTPError as error:
            try:
                detail = json.load(error).get("description", "")
            except ValueError:
                detail = ""
            raise TelegramError(f"{method}: HTTP {error.code} {detail}".rstrip()) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            raise TelegramError(f"{method}: {type(error).__name__}") from None
