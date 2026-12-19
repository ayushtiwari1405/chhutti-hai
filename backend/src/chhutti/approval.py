"""Safety checks and delivery for approved orders. No terminal code: the web screen will reuse this."""

import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .alerts import render
from .extraction import problems
from .telegram import TelegramError
from .texts import DISTRICTS

IST = timezone(timedelta(hours=5, minutes=30))
OPEN_ENDED_MAX_AGE_DAYS = 30
DATE_FIELDS = ("effectiveFrom", "effectiveTo")


def today_ist() -> date:
    return datetime.now(IST).date()


def blockers(order: dict, today: date, demo: bool = False) -> list[str]:
    """Reasons this order cannot be sent at all."""
    found = []
    for problem in problems(order):
        # A date that simply isn't written is allowed, with confirmation. A malformed one is not.
        field = problem.split(" ")[0]
        if field in DATE_FIELDS and problem.endswith("is missing or invalid") and order.get(field) is None:
            continue
        found.append(problem)
    if order.get("isSchoolOrder") is not True:
        return found

    district = order.get("district")
    if isinstance(district, str) and district.strip() and district not in DISTRICTS:
        found.append(f"'{district}' is not a district parents can subscribe to")
    start, end = order.get("effectiveFrom"), order.get("effectiveTo")
    if start is None and end is None:
        found.append("neither a start nor an end date is stated")
    exceptions = order.get("exceptions")
    if not isinstance(exceptions, list) or not all(isinstance(e, str) for e in exceptions):
        found.append("exceptions is missing or malformed")
    if found or demo:
        return found

    if end is not None:
        if date.fromisoformat(end) < today:
            found.append(f"this order expired on {end}")
    elif (today - date.fromisoformat(start)).days > OPEN_ENDED_MAX_AGE_DAYS:
        found.append(f"this order has no end date and started on {start}, over {OPEN_ENDED_MAX_AGE_DAYS} days ago")
    return found


def in_force(items: list[dict], today: date) -> list[dict]:
    """The sent orders that still apply, for the public page and the bot."""
    found = [
        item for item in items
        if item["status"] in ("APPROVED", "SENT", "WITHDRAWN") and not blockers(item["order"], today)
    ]
    # Newest issue date first, so an extension reads above the order it extends.
    found.sort(key=lambda i: (str(i["order"].get("orderDate") or ""), i["createdAt"]), reverse=True)
    return found


def missing_dates(order: dict) -> list[str]:
    return [f for f in DATE_FIELDS if order.get(f) is None]


def valid_note(note) -> bool:
    return isinstance(note, dict) and all(isinstance(note.get(k), str) and note[k].strip() for k in ("hi", "en"))


class OrderLog:
    """What has been approved, rejected and delivered. Local JSON for now."""

    def __init__(self, path):
        self.path = Path(path)
        self._data = json.loads(self.path.read_text()) if self.path.exists() else {}

    def get(self, order_id: str):
        return self._data.get(order_id)

    def put(self, order_id: str, record: dict):
        self._data[order_id] = record
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self._data, indent=2, ensure_ascii=False))
        os.replace(tmp, self.path)


class Refused(Exception):
    pass


def send(order_id, order, *, store, tg, log, today, demo=False, dates_confirmed=False, no_note_needed=False,
         voice=None):
    """Deliver to the district's subscribers. Returns (delivered, failed) as lists."""
    reasons = blockers(order, today, demo)
    if missing_dates(order) and not dates_confirmed:
        reasons.append("a date is not stated and that has not been confirmed")
    if order.get("note") is not None and not valid_note(order["note"]):
        reasons.append("the note must be written in both Hindi and English")
    elif order.get("exceptions") and order.get("note") is None and not no_note_needed:
        reasons.append("the order has exceptions and no note has been written")

    record = None if demo else log.get(order_id)
    if record:
        if record["status"] == "REJECTED":
            reasons.append("this order was rejected")
        elif record["status"] == "WITHDRAWN":
            reasons.append("this order was withdrawn")
        elif record["status"] == "SENT":
            reasons.append("this order has already been sent")
        elif record["order"] != order:
            reasons.append("this order was partly sent and can't be changed before the retry")
    if reasons:
        raise Refused("; ".join(reasons))

    already = set(record["delivered"]) if record else set()
    recipients = [c for c in store.subscribers(order["district"]) if c not in already]
    if not recipients and not already:
        raise Refused(f"nobody is subscribed to {order['district']}")

    def save(status):
        if not demo:
            log.put(order_id, {"status": status, "order": order, "delivered": sorted(already | set(delivered))})

    delivered, failed = [], []
    save("APPROVED")
    for chat_id in recipients:
        lang = store.get_lang(chat_id) or "hi"
        try:
            tg.call("sendMessage", chat_id=chat_id, text=render(order, lang, demo))
        except TelegramError as error:
            failed.append((chat_id, str(error)))
        else:
            delivered.append(chat_id)
            save("APPROVED")
            if voice:
                voice(chat_id, lang)
    if not failed:
        save("SENT")
    return delivered, failed


def follow_up_blockers(kind, order, reason, today, demo=False, no_note_needed=False) -> list[str]:
    """Reasons a correction or withdrawal can't be sent. A real withdrawal of a sent order is never blocked by age."""
    found = []
    if reason is not None and not valid_note(reason):
        found.append("the reason must be written in both Hindi and English")
    if kind == "WITHDRAW" and not demo:
        return found
    found += blockers(order, today, demo)
    if order.get("note") is not None and not valid_note(order["note"]):
        found.append("the note must be written in both Hindi and English")
    elif kind == "CORRECT" and order.get("exceptions") and order.get("note") is None and not no_note_needed:
        found.append("the order has exceptions and no note has been written")
    return found


def deliver(recipients, text_for, *, store, tg, on_delivered, voice=None):
    """Send text_for(lang) to each chat, skipping anyone who has left with /stop."""
    delivered, failed = [], []
    for chat_id in recipients:
        lang = store.get_lang(chat_id)
        if lang is None:
            continue
        try:
            tg.call("sendMessage", chat_id=chat_id, text=text_for(lang))
        except TelegramError as error:
            failed.append((chat_id, str(error)))
        else:
            delivered.append(chat_id)
            on_delivered(chat_id)
            if voice:
                voice(chat_id, lang)
    return delivered, failed
