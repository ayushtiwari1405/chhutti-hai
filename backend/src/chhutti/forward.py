"""Answers a forwarded message with the approved orders in force. No verdict, no model.

Only district names are read from the message, and none of it appears in the reply.
"""

import re
import unicodedata

from . import approval
from .alerts import dates_text, render
from .texts import DISTRICTS, TEXTS

MAX_REPLY = 4000  # Telegram refuses messages over 4096 characters

SPELLINGS = {
    "Lucknow": ("lucknow", "लखनऊ", "लखनउ"),
    "Kanpur Nagar": ("kanpur", "कानपुर"),
    "Budaun": ("budaun", "badaun", "बदायूं", "बदायुं"),
    "Gorakhpur": ("gorakhpur", "गोरखपुर"),
}
OTHER_DISTRICTS = ("kanpur dehat", "कानपुर देहात")  # would otherwise read as Kanpur Nagar


def _plain(text: str) -> str:
    """Lower case, with the Hindi marks people type inconsistently made the same."""
    return unicodedata.normalize("NFD", text).lower().replace("\u0901", "\u0902").replace("\u093c", "")


def districts_in(text: str) -> list[str]:
    text = _plain(text)
    for other in OTHER_DISTRICTS:
        text = text.replace(_plain(other), " ")
    found = []
    for district, spellings in SPELLINGS.items():
        for spelling in map(_plain, spellings):
            # Whole words only in English; Hindi endings may be written joined on.
            pattern = rf"(?<![a-z]){spelling}(?![a-z])" if spelling.isascii() else re.escape(spelling)
            if re.search(pattern, text):
                found.append(district)
                break
    return found


def _order_block(item: dict, lang: str) -> str:
    order = item["order"]
    if item["status"] == "WITHDRAWN":  # never repeat what was wrong
        return TEXTS[lang]["fwd_withdrawn"].format(
            district=DISTRICTS[order["district"]][lang],
            dates=dates_text(order.get("effectiveFrom"), order.get("effectiveTo"), lang),
        )
    return render(order, lang)


def reply_for(text: str, followed: set, lang: str, orders, today) -> str:
    t = TEXTS[lang]
    named = districts_in(text)
    districts = named or [d for d in DISTRICTS if d in followed]
    if not districts:
        return t["fwd_pick"]

    blocks = [] if named else [t["fwd_followed"]]
    for district in districts:
        found = approval.in_force(orders.by_district(district), today)
        if found:
            blocks += [_order_block(item, lang) for item in found]
        else:
            blocks.append(t["fwd_none"].format(district=DISTRICTS[district][lang]))

    footer = t["fwd_footer"]
    room = MAX_REPLY - len(footer) - len(t["fwd_more"]) - 4
    kept = []
    for block in blocks:
        if len("\n\n".join(kept + [block])) > room:
            kept.append(t["fwd_more"])
            break
        kept.append(block)
    return "\n\n".join(kept + [footer])
