"""Subscription storage. JsonStore is for local runs; a DynamoDB store will share its methods."""

import json
import os
from pathlib import Path


class JsonStore:
    def __init__(self, path):
        self.path = Path(path)
        self._data = {"langs": {}, "subscriptions": {}}
        if self.path.exists():
            self._data = json.loads(self.path.read_text())

    def _save(self):
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self._data, indent=2))
        os.replace(tmp, self.path)

    def get_lang(self, chat_id: str):
        return self._data["langs"].get(chat_id)

    def set_lang(self, chat_id: str, lang: str):
        self._data["langs"][chat_id] = lang
        self._save()

    def districts_for(self, chat_id: str) -> set[str]:
        return {d for d, chats in self._data["subscriptions"].items() if chat_id in chats}

    def set_subscribed(self, chat_id: str, district: str, subscribed: bool):
        chats = set(self._data["subscriptions"].get(district, []))
        (chats.add if subscribed else chats.discard)(chat_id)
        self._data["subscriptions"][district] = sorted(chats)
        self._save()

    def subscribers(self, district: str) -> list[str]:
        return list(self._data["subscriptions"].get(district, []))

    def forget(self, chat_id: str):
        self._data["langs"].pop(chat_id, None)
        for chats in self._data["subscriptions"].values():
            if chat_id in chats:
                chats.remove(chat_id)
        self._save()
