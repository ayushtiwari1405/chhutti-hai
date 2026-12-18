# Feature: Audio alert

**Status:** Implemented
**Date:** 2026-12-18
**Owner:** Ayush

## 1. Goal
A parent who finds reading hard, or is busy, can listen to the alert. It worked if a test send arrives on a phone as text plus a voice message that sounds right in Hindi and English.

## 2. Scope
- **In:** a voice message after every alert (order, correction, withdrawal, test), in the parent's language, for everyone, made with Amazon Polly
- **Out:** public page Listen button, opt-out setting, `review.py` and `admin.py` changes
- **Later:** opt-out command in the bot

## 3. User flow and behaviour
The parent gets the text alert, then a voice message without a second notification sound. Telegram doesn't play it automatically; they tap it.

The voice says the same facts as the text: headline, dates, each rule and the note, then "the official order link is in the message above". Emoji and links are not read, and ranges are spoken as "1 to 8" (`1 से 8`). A test send says it is a test; a withdrawal says to ignore the earlier message.

| Case | What happens |
|---|---|
| Polly or the voice upload fails | The text is still delivered and counted. The operator sees "N without audio". Audio is not retried |
| Text fails for a chat | No audio for that chat |
| Running out of request time | Text comes first for each chat, so a retry never depends on audio |

## 4. Architecture
- `alerts.py`: `speech(kind, order, lang, reason, demo)` builds the spoken text from the same `parts()` as the message. No model writes it.
- `voice.py` (new): calls Polly (voice Kajal, neural, `hi-IN` or `en-IN`, MP3). Audio is made once per language per send; the first upload returns a Telegram file ID that the rest reuse.
- `telegram.py`: `send_voice`, using a multipart upload from the standard library.
- `approval.py`: `send` and `deliver` take an optional `voice` step run after each delivered text, whose errors never affect the delivery record.

Alternative: store the MP3 in S3 and send Telegram a link. Rejected: more storage and permissions for no gain.

## 5. Data
Nothing stored. No schema change.

## 6. Interfaces
- `approve` and `follow-up` responses gain `audioFailed` (a count), shown on the review screen.
- IAM: the API function gets `polly:SynthesizeSpeech`.

## 7. Security and privacy
Polly receives only the alert wording and the operator's note or reason, never chat IDs. No new secrets.

## 8. Performance and scale
One or two Polly calls per send, plus one extra Telegram call per parent. That roughly halves how many parents fit in one request before a retry is needed.

## 9. Testing
Unit tests for the spoken text, reuse of the file ID, and every failure case. Real Polly audio checked for both languages, then a test send to the owner's phone to listen.

## 10. Rollout and rollback
`sam deploy`, then `publish_web.py`. To roll back, revert the commit and redeploy.

## 11. Open questions
- Whether Kajal reads Hindi class ranges and times naturally. Only listening will tell.

## 12. Implementation notes
Built on 2026-12-18 as planned. Checked: real Polly audio in both languages, and Telegram accepting the upload format. Not yet checked: a voice message arriving on a phone, and how natural it sounds.
