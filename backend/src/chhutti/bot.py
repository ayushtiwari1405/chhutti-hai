"""Handles one Telegram update. Knows nothing about polling, webhooks or where data lives."""

from . import approval, forward
from .telegram import TelegramError
from .texts import CHOOSE_LANGUAGE, DISTRICTS, LANGS, PRIVATE_ONLY, TEXTS


def handle(update: dict, store, tg, orders=None):
    """Without `orders`, forwarded messages can't be checked and get the help text."""
    if "callback_query" in update:
        _on_button(update["callback_query"], store, tg)
    elif "message" in update:
        _on_message(update["message"], store, tg, orders)


def _language_keyboard():
    return {"inline_keyboard": [[{"text": name, "callback_data": f"lang:{code}"} for code, name in LANGS.items()]]}


def _district_keyboard(lang, selected):
    buttons = [
        {"text": ("✅ " if key in selected else "") + names[lang], "callback_data": f"d:{key}"}
        for key, names in DISTRICTS.items()
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([{"text": TEXTS[lang]["done_button"], "callback_data": "done"}])
    return {"inline_keyboard": rows}


def _summary(lang, selected):
    names = [n[lang] for key, n in DISTRICTS.items() if key in selected]
    joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + TEXTS[lang]["and"] + names[-1]
    return TEXTS[lang]["done"].format(districts=joined)


def _on_message(message, store, tg, orders):
    chat = message["chat"]
    words = message.get("text", "").split()
    command = words[0].split("@")[0].lower() if words else ""

    if chat["type"] != "private":
        if command.startswith("/"):
            tg.call("sendMessage", chat_id=chat["id"], text=PRIVATE_ONLY)
        return

    chat_id = str(chat["id"])
    lang = store.get_lang(chat_id)

    if command == "/stop":
        store.forget(chat_id)
        text = TEXTS[lang]["stopped"] if lang else f"{TEXTS['hi']['stopped']}\n\n{TEXTS['en']['stopped']}"
        tg.call("sendMessage", chat_id=chat_id, text=text)
    elif command in ("/start", "/language") or lang is None:
        tg.call("sendMessage", chat_id=chat_id, text=CHOOSE_LANGUAGE, reply_markup=_language_keyboard())
    elif command == "/districts":
        tg.call(
            "sendMessage", chat_id=chat_id, text=TEXTS[lang]["pick"],
            reply_markup=_district_keyboard(lang, store.districts_for(chat_id)),
        )
    elif command.startswith("/") or orders is None:
        tg.call("sendMessage", chat_id=chat_id, text=TEXTS[lang]["help"])
    else:
        text = message.get("text") or message.get("caption")
        tg.call("sendMessage", chat_id=chat_id, text=_check(text, chat_id, lang, store, orders))


def _check(text, chat_id, lang, store, orders):
    if not text:
        return TEXTS[lang]["fwd_send_text"]
    try:
        return forward.reply_for(text, store.districts_for(chat_id), lang, orders, approval.today_ist())
    except Exception as error:
        print(f"forward check failed: {type(error).__name__}")  # never log the message
        return TEXTS[lang]["fwd_error"]


def _on_button(query, store, tg):
    toast = None
    try:
        message = query.get("message")
        if not message or message["chat"]["type"] != "private":
            return
        chat_id = str(message["chat"]["id"])
        data = query.get("data", "")
        lang = store.get_lang(chat_id)

        def edit(text, markup=None):
            params = {"chat_id": chat_id, "message_id": message["message_id"], "text": text}
            if markup:
                params["reply_markup"] = markup
            try:
                tg.call("editMessageText", **params)
            except TelegramError as error:
                if "message is not modified" not in str(error):
                    raise

        if data.startswith("lang:") and data[5:] in LANGS:
            lang = data[5:]
            store.set_lang(chat_id, lang)
            edit(TEXTS[lang]["pick"], _district_keyboard(lang, store.districts_for(chat_id)))
        elif lang and data.startswith("d:") and data[2:] in DISTRICTS:
            district = data[2:]
            store.set_subscribed(chat_id, district, district not in store.districts_for(chat_id))
            edit(TEXTS[lang]["pick"], _district_keyboard(lang, store.districts_for(chat_id)))
        elif lang and data == "done":
            selected = store.districts_for(chat_id)
            if selected:
                edit(_summary(lang, selected))
            else:
                toast = TEXTS[lang]["pick_one"]
    finally:
        answer = {"callback_query_id": query["id"]}
        if toast:
            answer |= {"text": toast, "show_alert": True}
        tg.call("answerCallbackQuery", **answer)
