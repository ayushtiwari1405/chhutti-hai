"""User-facing bot strings. District keys match what the extractor outputs."""

LANGS = {"hi": "हिंदी", "en": "English"}

DISTRICTS = {
    "Lucknow": {"hi": "लखनऊ", "en": "Lucknow"},
    "Kanpur Nagar": {"hi": "कानपुर नगर", "en": "Kanpur Nagar"},
    "Budaun": {"hi": "बदायूँ", "en": "Budaun"},
    "Gorakhpur": {"hi": "गोरखपुर", "en": "Gorakhpur"},
}

CHOOSE_LANGUAGE = "भाषा चुनें / Choose your language"
PRIVATE_ONLY = "कृपया मुझे सीधे मैसेज करें / Please message me directly"

TEXTS = {
    "hi": {
        "pick": "अपने ज़िले चुनें (एक से ज़्यादा चुन सकते हैं), फिर 'हो गया' दबाएँ।",
        "done_button": "हो गया",
        "pick_one": "कम से कम एक ज़िला चुनें",
        "done": "आपको इन ज़िलों के स्कूल अलर्ट मिलेंगे: {districts}\n\n/districts ज़िले बदलें\n/language भाषा बदलें\n/stop अलर्ट बंद करें",
        "and": " और ",
        "stopped": "अलर्ट बंद कर दिए गए हैं और आपकी जानकारी हटा दी गई है। दोबारा शुरू करने के लिए /start भेजें।",
        "help": "/districts ज़िले बदलें\n/language भाषा बदलें\n/stop अलर्ट बंद करें",
    },
    "en": {
        "pick": "Pick your districts (you can choose more than one), then tap Done.",
        "done_button": "Done",
        "pick_one": "Pick at least one district",
        "done": "You'll get school alerts for {districts}.\n\n/districts to change districts\n/language to change language\n/stop to unsubscribe",
        "and": " and ",
        "stopped": "Alerts are off and your details have been deleted. Send /start to subscribe again.",
        "help": "/districts to change districts\n/language to change language\n/stop to unsubscribe",
    },
}
