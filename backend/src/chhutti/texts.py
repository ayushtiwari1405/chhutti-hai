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
        "done": "आपको इन ज़िलों के स्कूल अलर्ट मिलेंगे: {districts}\n\n/districts ज़िले बदलें\n/language भाषा बदलें\n/stop अलर्ट बंद करें\n\nस्कूल के बारे में कोई मैसेज मिला? मुझे फ़ॉरवर्ड करें, मैं सरकारी आदेश दिखाऊँगा।",
        "and": " और ",
        "stopped": "अलर्ट बंद कर दिए गए हैं और आपकी जानकारी हटा दी गई है। दोबारा शुरू करने के लिए /start भेजें।",
        "help": "/districts ज़िले बदलें\n/language भाषा बदलें\n/stop अलर्ट बंद करें\n\nस्कूल के बारे में कोई मैसेज मिला? मुझे फ़ॉरवर्ड करें, मैं सरकारी आदेश दिखाऊँगा।",
        "fwd_followed": "आपके मैसेज में मुझे कोई ऐसा ज़िला नहीं मिला जो मैं देखता हूँ, इसलिए आपके चुने हुए ज़िले दिखा रहा हूँ।",
        "fwd_none": "{district} के लिए मेरे पास अभी कोई मंज़ूर आदेश नहीं है। इसका मतलब यह नहीं कि आपका मैसेज झूठा है या स्कूल खुले हैं। अपने स्कूल से पूछ लें।",
        "fwd_withdrawn": "❌ {district}: {dates} का एक आदेश वापस ले लिया गया है। अपने स्कूल से पूछ लें।",
        "fwd_footer": "अपने मैसेज को इससे मिलाकर देखें। मैं सिर्फ़ मंज़ूर आदेश दिखाता हूँ, आपके मैसेज को सही या ग़लत नहीं बताता।",
        "fwd_more": "और आदेश वेबसाइट पर हैं।",
        "fwd_pick": "मैसेज में ज़िले का नाम नहीं मिला। /districts से अपना ज़िला चुनें, फिर दोबारा भेजें।",
        "fwd_send_text": "मैं सिर्फ़ लिखे हुए मैसेज पढ़ सकता हूँ। कृपया मैसेज का टेक्स्ट भेजें।",
        "fwd_error": "अभी जाँच नहीं हो पाई। कृपया थोड़ी देर में फिर कोशिश करें।",
    },
    "en": {
        "pick": "Pick your districts (you can choose more than one), then tap Done.",
        "done_button": "Done",
        "pick_one": "Pick at least one district",
        "done": "You'll get school alerts for {districts}.\n\n/districts to change districts\n/language to change language\n/stop to unsubscribe\n\nGot a message about school? Forward it to me and I'll show the official orders.",
        "and": " and ",
        "stopped": "Alerts are off and your details have been deleted. Send /start to subscribe again.",
        "help": "/districts to change districts\n/language to change language\n/stop to unsubscribe\n\nGot a message about school? Forward it to me and I'll show the official orders.",
        "fwd_followed": "I didn't find a district I cover in your message, so here are the districts you follow.",
        "fwd_none": "I have no approved order in force for {district}. That does not mean your message is false, or that schools are open. Check with your school.",
        "fwd_withdrawn": "❌ {district}: an order for {dates} was withdrawn. Check with your school.",
        "fwd_footer": "Compare your message with this. I only show approved orders; I don't judge whether your message is true.",
        "fwd_more": "More orders are on the website.",
        "fwd_pick": "I found no district name in the message. Pick yours with /districts, then send it again.",
        "fwd_send_text": "I can only read written messages. Please send the text.",
        "fwd_error": "I couldn't check just now. Please try again in a while.",
    },
}
