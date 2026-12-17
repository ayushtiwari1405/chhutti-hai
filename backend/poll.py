"""Run the Telegram bot locally by long polling.  Usage (from backend/): .venv/bin/python poll.py"""

import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from chhutti.bot import handle  # noqa: E402
from chhutti.store import JsonStore  # noqa: E402
from chhutti.telegram import Telegram, TelegramError  # noqa: E402


def main():
    match = re.search(r"(?m)^TELEGRAM_BOT_TOKEN=(.+)$", (ROOT.parent / ".env").read_text())
    if not match:
        sys.exit("TELEGRAM_BOT_TOKEN is not set in .env")
    tg = Telegram(match.group(1).strip().strip("\"'"))
    store = JsonStore(ROOT / ".subscribers.local.json")
    try:
        me = tg.call("getMe")
    except TelegramError as error:
        sys.exit(str(error))
    print(f"@{me['username']} is running. Ctrl+C to stop.", flush=True)

    offset = 0
    while True:
        try:
            updates = tg.poll(offset)
        except TelegramError as error:
            print(f"retrying: {error}", flush=True)
            time.sleep(3)
            continue
        for update in updates:
            offset = update["update_id"] + 1
            try:
                handle(update, store, tg)
            except Exception as error:
                print(f"update {update['update_id']} failed: {type(error).__name__}: {error}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
