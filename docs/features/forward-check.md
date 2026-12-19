# Feature: Is this forward real?

**Status:** Implemented
**Date:** 2026-12-19
**Owner:** ayushtiwari1405

## 1. Goal
A parent who gets a forwarded "school closed" message can send it to the bot and see the official orders in force, with links, to compare against. It works if they get that reply within a few seconds.

## 2. Scope
- **In:** text messages and photo captions in a private chat; finding district names in Hindi or English; replying with the approved orders in force.
- **Out (not doing):** a true/false verdict, any AI model, reading screenshots, comparing dates or classes.
- **Later:** screenshots, date mismatch warnings.

## 3. User flow and behaviour
1. A parent forwards or types any non-command text.
2. The bot looks for district names in it. If there are none, it uses the districts the parent follows.
3. For each district it replies with the approved orders in force (the same ones the public page shows), in the parent's language, each with its official link, and asks them to compare.

| Case | Reply |
|---|---|
| No order in force | "I have no approved order for <district>. That does not mean the message is false, or that schools are open. Check with the school." |
| Order was withdrawn | Says it was withdrawn and gives its dates; repeats none of its content |
| No district named or followed | Asks them to pick with /districts |
| Photo or voice note with no caption | Asks for the text |
| Parent has no language yet | Language buttons, as today |
| `/help` or an unknown command | Help text, as today, now mentioning forwards |
| Group chat | Unchanged |
| Order lookup fails | "I couldn't check just now, please try again" |

## 4. Architecture
- `chhutti/forward.py` (new): `districts_in(text)` and `reply_for(districts, lang, orders, today)`. Pure functions.
- `chhutti/approval.py`: gains the "what is in force" filter and sort, moved from `district_status` so the bot and the public page can't disagree.
- `chhutti/bot.py`: non-command text goes to `forward`. `handle` takes an optional `orders` object with `by_district`; without it (`poll.py`), behaviour stays as today.
- `handlers/webhook.py`: passes `Orders`.

Alternative considered: have Gemini read the message. Rejected: forwards can hold personal details, which would leave AWS for a free tier that may use them.

## 5. Data
No new data or schema. The forwarded text is neither stored nor logged.

## 6. Interfaces
No new routes, commands or screens. `template.yaml`: the webhook function gets `ORDERS_TABLE` and `dynamodb:Query` on the orders table's `district` index. New wording in `texts.py`, Hindi and English.

## 7. Security and privacy
The bot only quotes approved orders through the existing fixed templates; nothing from the parent's message appears in the reply. The webhook can only read orders. Telegram secret check unchanged.

## 8. Performance and scale
One index query per district, at most four. Replies are cut off below Telegram's 4096-character limit at a whole order, with a pointer to the public page.

## 9. Testing
Unit tests for district matching (Hindi spellings such as बदायूँ / बदायूं, English, several, none) and every row in the table above; existing tests still pass. After deploy: forward a real message from a phone, then rerun the upload-and-test-send flow.

## 10. Rollout and rollback
`sam build`, `sam deploy`. To undo, revert the commit and redeploy. Drop the feature if it isn't working by 21:00 on Dec 19.

## 11. Open questions
- Test sends are not "in force", so unless a real current order has been approved, the demo shows the "no approved order" reply.

## 12. Implementation notes
Built as designed. The subscribe summary also mentions forwarding. Deployed on Dec 19; 185 tests pass. Not yet tried from a phone.
