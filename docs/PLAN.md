# Plan

Starts Thu Dec 17, 21:00 IST. Deadline Sun Dec 20, 23:59 IST.

## Open decisions
Defaults apply unless changed.

| Decision | Default |
|---|---|
| Team | Solo |
| Backend language | Python |
| Alert channel | Telegram |
| Region | ap-south-1 (change if Bedrock test fails) |
| Demo district | Lucknow |

## Thu 17 night: prove it's possible
- [ ] Complete `SETUP.md`
- [ ] First commit and public repo
- [ ] Collect ~10 real closure orders into `samples/`, with source URLs in `samples/SOURCES.md` (mix: clean PDF, phone photo, timing change, extension of an earlier order)
- [ ] Spike: run them through Bedrock, compare district / dates / classes by hand

**Gate:** 8/10 correct on those three fields → continue. Otherwise try another model, then narrow to typed orders. If still bad, switch to idea #2 (Subah) by Friday noon.

## Fri 18: end to end, ugly
- [ ] SAM stack: bucket, tables, HTTP API
- [ ] Upload → extract → `PENDING_REVIEW`
- [ ] Approve → Telegram message arrives
- [ ] Telegram `/start` → pick district and language

**Done when** a real order becomes a message on your phone.

## Sat 19: make it usable
- [ ] Public page: pick district, see "closed / open / late start" + source order
- [ ] Review screen: original beside editable extraction
- [ ] Hindi and English alerts
- [ ] Failure states: unreadable file, not a closure order, expired order
- [ ] Deploy frontend on Amplify
- [ ] Draft video script, record a rough take

**Feature freeze: Sat 23:59.**

## Sun 20: ship
- [ ] 10:00 bug fixes only
- [ ] 13:00 record and edit video
- [ ] 16:00 README and writeup
- [ ] 19:00 submit, using `SUBMISSION.md`
- [ ] 19:00-23:59 buffer

## Cut order
If behind, drop from the top:
1. Public page polish
2. Language switch (Hindi only)
3. Multiple districts (Lucknow only)
4. Telegram self-subscribe (hardcode your chat ID)

Never cut: real order in, human approval, message on a phone, the video.

## Stretch (only if ahead on Saturday)
- "Is this forward real?": paste a WhatsApp screenshot, check it against approved orders
- Audio alert with Amazon Polly in Hindi
