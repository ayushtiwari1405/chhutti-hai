# Feature: Telegram subscribe flow

**Status:** Implemented
**Date:** 2026-12-17
**Owner:** Ayush

## 1. Goal
A parent opens the bot and, in under 30 seconds, is subscribed to school-closure alerts for their districts in Hindi or English. It worked if we can do it on a real phone and then list the right chat IDs for a district.

## 2. Scope
- **In:** language choice, subscribing to several districts, unsubscribing, a local runner to test tonight
- **Out:** sending order alerts, filtering by class, admin features
- **Later (Friday):** Lambda webhook + DynamoDB, approve → alert

## 3. User flow and behaviour
1. `/start` → "भाषा चुनें / Choose your language" with buttons **हिंदी** and **English**
2. The same message becomes "Pick your districts", with a toggle per district and a **Done** button:
   ```
   [✅ Lucknow]     [   Kanpur Nagar]
   [   Budaun]      [✅ Gorakhpur   ]
   [            Done              ]
   ```
3. Each tap subscribes or unsubscribes immediately. **Done** shows: "You'll get alerts for Lucknow and Gorakhpur. /districts to change, /stop to unsubscribe."

Commands: `/districts` reopens the toggles, `/language` changes language, `/stop` removes all subscriptions and the saved language.

Edge cases:
- **Done** with nothing selected → "Pick at least one district", toggles stay
- `/districts` before choosing a language → ask for language first
- `/start` again → existing subscriptions are kept and shown ticked
- Any other text → short help listing the commands
- Group chats → "Message me directly", nothing stored
- Unknown or stale button data → ignored, callback still answered so the button stops spinning

## 4. Architecture
- `bot.py`: handles one Telegram update. Takes a store and a Telegram client as arguments, knows nothing about where it runs.
- `store.py`: subscription storage interface. JSON-file version tonight, DynamoDB version on Friday.
- `telegram.py`: thin Bot API client on `urllib`. No new dependency; we use about four methods.
- `texts.py`: all user-facing strings in Hindi and English, plus district names.
- `backend/poll.py`: local runner, long-polls `getUpdates` and passes each update to `bot.py`. On Friday a Lambda webhook handler replaces it.

Alternative: `python-telegram-bot`. Rejected: an async framework and an extra Lambda dependency for a very small flow.

## 5. Data
Follows the existing Subscribers table (PK `district`, SK `chatId`), one item per followed district. Language is per chat, so it moves to its own item:

- `{district: "Lucknow", chatId: "123"}`: subscription
- `{district: "#chat", chatId: "123", lang: "hi"}`: the chat's language

District keys are the English names the extractor outputs (`Lucknow`, `Kanpur Nagar`, `Budaun`, `Gorakhpur`), so approved orders match subscribers directly. `ARCHITECTURE.md` is updated in the same change.

## 6. Interfaces
- Commands: `/start`, `/districts`, `/language`, `/stop`
- Run locally: `cd backend && .venv/bin/python poll.py`
- Config: `TELEGRAM_BOT_TOKEN` from `.env`. No new variables.

## 7. Security and privacy
- We store only chat ID, language and districts. No names, usernames, phone numbers or message text.
- District and language from button data are checked against the allowed lists.
- A chat can only change its own subscriptions: the chat ID comes from Telegram's update, never from button data.
- The token is never logged, including in error messages (it is part of the Bot API URL).
- The local data file is gitignored.

## 8. Performance and scale
Demo scale. Finding a chat's districts is 4 key lookups; finding a district's subscribers is one query.

## 9. Testing
- Unit tests with a fake Telegram client: each command, toggling on and off, Done with nothing selected, stale button data, group chat, `/stop`
- Manual: run `poll.py`, go through the flow on your phone in both languages

## 10. Rollout and rollback
Local only tonight, nothing deployed. Stop `poll.py` to turn it off. Telegram doesn't allow polling while a webhook is set, so Friday's deploy ends local polling.

## 11. Open questions
- None blocking.

## 12. Implementation notes
Built as designed on 2026-12-17. Unit tests pass, and the flow was tested by hand on a phone against the local runner.
