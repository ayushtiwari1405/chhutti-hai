"""Turns an approved order into the message a parent receives. Fixed templates only."""

from datetime import date

from .extraction import class_range
from .texts import DISTRICTS

MONTHS = {
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
    "hi": "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(),
}

T = {
    "en": {
        "TIMING_CHANGE": "school timings changed",
        "ONLINE": "classes moving online",
        "CLOSED": "school holiday for {classes}",
        "MIXED": "school update",
        "range": "{start} to {end}",
        "until": "Until {end}",
        "from": "From {start}, until further orders",
        "rule_CLOSED": "closed",
        "rule_TIMING_CHANGE": "school runs {times}",
        "rule_ONLINE": "classes online",
        "rule_ONLINE_fallback": "classes online where possible, otherwise school runs {times}",
        "times": "{start} to {end}",
        "official": "Official order: {url}",
        "to": " to ",
        "say_test": "This is a test. This is an old order",
        "say_link": "The official order link is in the message above",
        "test": "🧪 TEST: this is an old order",
        "correction": "✏️ Correction: this replaces our earlier message",
        "withdrawn": "❌ Withdrawn: {title}",
        "ignore": "Please ignore our earlier message about this. Check with your school.",
    },
    "hi": {
        "TIMING_CHANGE": "स्कूल का समय बदला",
        "ONLINE": "पढ़ाई ऑनलाइन",
        "CLOSED": "{classes} की छुट्टी",
        "MIXED": "स्कूल अपडेट",
        "range": "{start} से {end}",
        "until": "{end} तक",
        "from": "{start} से, अगले आदेश तक",
        "rule_CLOSED": "छुट्टी",
        "rule_TIMING_CHANGE": "स्कूल {times}",
        "rule_ONLINE": "पढ़ाई ऑनलाइन",
        "rule_ONLINE_fallback": "जहाँ हो सके पढ़ाई ऑनलाइन, नहीं तो स्कूल {times}",
        "times": "{start} से {end} बजे तक",
        "official": "सरकारी आदेश: {url}",
        "to": " से ",
        "say_test": "यह एक टेस्ट है। यह पुराना आदेश है",
        "say_link": "सरकारी आदेश का लिंक ऊपर के संदेश में है",
        "test": "🧪 टेस्ट: यह पुराना आदेश है",
        "correction": "✏️ सुधार: यह हमारे पिछले संदेश की जगह लेता है",
        "withdrawn": "❌ वापस लिया गया: {title}",
        "ignore": "इस बारे में हमारा पिछला संदेश न मानें। अपने स्कूल से पूछ लें।",
    },
}


def classes_text(value: str, lang: str) -> str:
    parsed = class_range(value)
    if len(parsed) != 2:
        return value
    low, high = parsed
    if low is None:
        return f"Classes up to {high}" if lang == "en" else f"कक्षा {high} तक"
    if low == 0:
        return f"Nursery to Class {high}" if lang == "en" else f"नर्सरी से कक्षा {high}"
    return f"Classes {low}–{high}" if lang == "en" else f"कक्षा {low}–{high}"


def time_text(value: str, lang: str) -> str:
    hour, minute = map(int, value.split(":"))
    clock = f"{hour % 12 or 12}:{minute:02d}"
    if lang == "en":
        return f"{clock} {'AM' if hour < 12 else 'PM'}"
    if 4 <= hour < 12:
        period = "सुबह"
    elif 12 <= hour < 16:
        period = "दोपहर"
    elif 16 <= hour < 20:
        period = "शाम"
    else:
        period = "रात"
    return f"{period} {clock}"


def _day(d: date, lang: str, year=True) -> str:
    text = f"{d.day} {MONTHS[lang][d.month - 1]}"
    return f"{text} {d.year}" if year else text


def dates_text(start: str | None, end: str | None, lang: str) -> str:
    t = T[lang]
    a = date.fromisoformat(start) if start else None
    b = date.fromisoformat(end) if end else None
    if a and b:
        if a == b:
            return _day(a, lang)
        return t["range"].format(start=_day(a, lang, year=a.year != b.year), end=_day(b, lang))
    if b:
        return t["until"].format(end=_day(b, lang))
    return t["from"].format(start=_day(a, lang))


def _rule_text(rule: dict, lang: str) -> str:
    t = T[lang]
    action = rule["action"]
    times = None
    if rule.get("start") and rule.get("end"):
        times = t["times"].format(start=time_text(rule["start"], lang), end=time_text(rule["end"], lang))
    if action == "ONLINE":
        what = t["rule_ONLINE_fallback"].format(times=times) if times else t["rule_ONLINE"]
    elif action == "TIMING_CHANGE":
        what = t["rule_TIMING_CHANGE"].format(times=times)
    else:
        what = t["rule_CLOSED"]
    return f"{classes_text(rule['classes'], lang)}: {what}"


def parts(order: dict, lang: str) -> dict:
    """The wording shared by the Telegram message and the web page. The order must pass approval.blockers()."""
    t = T[lang]
    rules = order["rules"]
    actions = {r["action"] for r in rules}
    if actions == {"CLOSED"} and len(rules) == 1:
        what = t["CLOSED"].format(classes=classes_text(rules[0]["classes"], lang))
    elif len(actions) == 1 and actions != {"CLOSED"}:
        what = t[actions.pop()]
    else:
        what = t["MIXED"]
    note = order.get("note")
    return {
        "title": f"{DISTRICTS[order['district']][lang]}: {what}",
        "dates": dates_text(order.get("effectiveFrom"), order.get("effectiveTo"), lang),
        "rules": [_rule_text(r, lang) for r in rules],
        "note": note[lang] if note else None,
    }


def render(order: dict, lang: str, demo: bool = False) -> str:
    """The order must already have passed approval.blockers()."""
    t = T[lang]
    p = parts(order, lang)
    blocks = [t["test"]] if demo else []
    blocks.append(f"🏫 {p['title']}\n{p['dates']}")
    blocks.append("\n".join(f"• {line}" for line in p["rules"]))
    if p["note"]:
        blocks.append(f"⚠️ {p['note']}")
    blocks.append(t["official"].format(url=order["sourceUrl"]))
    return "\n\n".join(blocks)


def render_follow_up(kind: str, order: dict, lang: str, reason: dict | None = None, demo: bool = False) -> str:
    """A CORRECT or WITHDRAW message about an order parents already received."""
    t = T[lang]
    blocks = [t["test"]] if demo else []
    if kind == "CORRECT":
        blocks.append(t["correction"])
        if reason:
            blocks.append(reason[lang])
        blocks.append(render(order, lang))
    else:
        p = parts(order, lang)
        blocks.append(f"{t['withdrawn'].format(title=p['title'])}\n{p['dates']}")
        blocks.append(t["ignore"])
        if reason:
            blocks.append(reason[lang])
        blocks.append(t["official"].format(url=order["sourceUrl"]))
    return "\n\n".join(blocks)


def speech(kind: str, order: dict, lang: str, reason: dict | None = None, demo: bool = False) -> str:
    """The spoken form of a NEW, CORRECT or WITHDRAW message: same facts, no emoji or links."""
    t = T[lang]
    p = parts(order, lang)
    lines = [t["say_test"]] if demo else []
    if kind == "CORRECT":
        lines.append(t["correction"])
    if kind == "WITHDRAW":
        lines += [t["withdrawn"].format(title=p["title"]), p["dates"], t["ignore"], (reason or {}).get(lang)]
    else:
        lines += [(reason or {}).get(lang), p["title"], p["dates"], *p["rules"], p["note"], t["say_link"]]
    text = ". ".join(line.strip().rstrip(".।") for line in lines if line)
    for mark in ("✏️", "❌", "⚠️", "🏫", "🧪"):
        text = text.replace(mark, "")
    return " ".join(text.replace("–", t["to"]).split()) + "."
