# Feature: Approve an order and alert parents

**Status:** Approved
**Date:** 2026-12-17
**Owner:** Ayush

## 1. Goal
An operator checks an extracted order, approves it, and subscribers to that district get the alert on Telegram in their language. It worked if a real order from our samples arrives on a phone in Hindi and in English, and nothing can be sent without the operator typing `send`.

## 2. Scope
- **In:** terminal review, alert messages in Hindi and English, safety checks, sending to subscribers, a local record of what was sent
- **Out:** web review screen (Saturday), uploading to S3, calling Bedrock from the review command
- **Later (Friday):** DynamoDB and Lambda behind the same logic

## 3. User flow and behaviour
1. `cd backend && .venv/bin/python review.py 01 --demo` loads sample 01. Until Bedrock works, the "extraction" comes from `samples/labels.json`.
2. The terminal shows the extracted fields, the source link, any exceptions and warnings, the number of subscribers, and **both alerts exactly as parents will see them**.
3. The operator types one of: `send`, `edit` (opens the fields in `$EDITOR`, then re-checks and shows it again), `reject`, `quit`.
4. On `send`, each subscriber of the district gets the alert in their language, and the terminal prints how many were delivered or failed.

Example alert:
```
🏫 Lucknow: school timings changed
2 Jan to 10 Jan 2023

• Classes 1–8: school runs 10:00 AM to 2:00 PM

⚠️ Government council (परिषदीय) schools stay on winter vacation.

Official order: https://cdn.s3waas.gov.in/...
```

### Safety checks
| Case | What happens |
|---|---|
| Not a school order, no rules, invalid dates or times, unknown district | Cannot send. `edit` or `reject` |
| Order flags an exception | Cannot send until the operator writes a note in Hindi **and** English, or types `no note needed` |
| Start or end date not stated | Extra confirmation. The alert says "Until further orders" or "Until 27 Jan 2024" |
| End date has passed (IST) | Cannot send, unless run with `--demo`, which puts "TEST: this is an old order" at the top |
| **No end date and it started over 30 days ago** | Treated as expired, same as above. Otherwise a summer order from April 2023 would go out as current |

### Failures
- Already sent → refuses to send again. `--demo` sends can be repeated, for testing and video takes.
- One subscriber fails (for example they blocked the bot) → the rest still get it. Re-running sends only to those who didn't.
- No subscribers for the district → says so, sends nothing.

## 4. Architecture
- `chhutti/alerts.py`: order + language → message text. Pure function, all wording from fixed templates, no model involved.
- `chhutti/approval.py`: safety checks and sending. No terminal code, so Saturday's web screen calls the same functions.
- `backend/review.py`: the terminal interface.
- `chhutti/extraction.py`: gains an `exceptions` field, separate from `warnings`. Blocking on a dedicated list is reliable; guessing which free-text warnings are exceptions is not. Doing it now means the Bedrock test measures the final schema.

Alternative: have the model write the alert text. Rejected: fixed templates can't invent a date or a closure.

## 5. Data
- Orders get `exceptions: string[]`, `note: {hi, en} | null`, `sourceUrl`.
- `samples/labels.json` gets `exceptions` for the orders that have them.
- Local, gitignored `.orders.local.json`: per order, its status (`APPROVED` / `REJECTED`) and the chat IDs already delivered to. Maps onto the Orders table on Friday.

## 6. Interfaces
- `review.py <sample-number> [--demo]`
- No new env vars.

## 7. Security and privacy
- Only someone with this laptop and `.env` can send. Admin auth for the deployed version comes with the web screen.
- Messages are sent as plain text, so text from a document can't inject Telegram formatting or hidden links.
- The source link comes from our own sample list, never from model output.
- If the model misses an exception, nothing blocks automatically. The operator still sees the full preview and source link before typing `send`.

## 8. Performance and scale
Demo scale: subscribers are messaged one by one.

## 9. Testing
- Unit tests: alert text for each action in both languages, every row of the safety table (with a fixed "today"), partial failure and re-run, double send.
- Manual: subscribe on the phone, send sample 01 and sample 06 with `--demo`, in both languages.

## 10. Rollout and rollback
Local only. Nothing sends unless `review.py` is run and `send` is typed. A delivered Telegram message can't be reliably recalled.

## 11. Open questions
- None blocking.

## 12. Implementation notes
_After building._
