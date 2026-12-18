"""Sends an alert again as a voice message, using Amazon Polly. Audio never affects delivery."""

VOICE = "Kajal"  # one neural voice that speaks both Hindi and Indian English
CODES = {"hi": "hi-IN", "en": "en-IN"}


class Speaker:
    """Call with (chat_id, lang) after the text has been delivered. Failures are counted, never raised."""

    def __init__(self, polly, tg, text_for):
        self.polly, self.tg, self.text_for = polly, tg, text_for
        self.failed = 0
        self._ready = {}  # lang -> audio bytes, then Telegram's file ID; None if Polly failed

    def _synthesize(self, lang):
        response = self.polly.synthesize_speech(
            Text=self.text_for(lang), VoiceId=VOICE, Engine="neural", LanguageCode=CODES[lang], OutputFormat="mp3"
        )
        return response["AudioStream"].read()

    def __call__(self, chat_id: str, lang: str):
        try:
            if lang not in self._ready:
                self._ready[lang] = None  # don't ask Polly again for every parent if it is down
                self._ready[lang] = self._synthesize(lang)
            audio = self._ready[lang]
            if audio is None:
                raise RuntimeError("no audio")
            if isinstance(audio, str):
                self.tg.call("sendVoice", chat_id=chat_id, voice=audio, disable_notification=True)
            elif file_id := self.tg.send_voice(chat_id, audio):
                self._ready[lang] = file_id
        except Exception as error:
            self.failed += 1
            print(f"audio failed: {type(error).__name__}")
