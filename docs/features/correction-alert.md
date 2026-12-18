# Feature: Withdraw or correct a sent order

**Status:** Implemented
**Date:** 2026-12-18
**Owner:** Ayush

## 1. Goal
A wrong alert can be taken back. It worked if everyone who got the wrong message gets a clear follow-up in their language, and the public page stops showing the wrong information at once.

## 2. Scope
- **In:** withdraw, correct, retry of failed follow-ups, public page notice, review screen controls
- **Out:** editing or deleting the original Telegram message, `admin.py` support, changing the district (withdraw and upload again)
- **Later:** one order automatically superseding another

## 3. User flow and behaviour
On an order that has been sent (fully or partly), the operator picks:
- **Withdraw:** optional reason in Hindi and English.
- **Correct:** edit the fields, optional reason.

Both show the exact messages and the recipient count, then need a confirmation.

```
❌ Withdrawn: Lucknow: school timings changed
2 Jan to 10 Jan 2023

Please ignore our earlier message about this. Check with your school.
```
A correction is the normal alert with "✏️ Correction: this replaces our earlier message" on top.

| Case | What happens |
|---|---|
| Who receives | Everyone the order was delivered to; a correction also goes to current district subscribers. Anyone who sent `/stop` gets nothing |
| Some follow-ups fail | **Retry** sends only to those still missing. Meanwhile the only other action allowed is withdrawing a pending correction, so a blocked bot can't trap an order |
| Correction fails the safety checks (expired, bad fields) | Refused. Withdraw is still possible |
| Withdrawn order | Final. It can't be sent, corrected or withdrawn again |
| Corrected order | Can be corrected or withdrawn again |
| Test sends | They are not recorded, so **Test withdrawal / correction** goes to current district subscribers with the TEST line, saves nothing and changes nothing public. This is for the video |

### Public page
- From confirmation, even if some messages fail: a withdrawn order shows "This notice was withdrawn. Check with your school." until its dates have passed. It never says schools are open.
- A corrected order shows the new details, labelled "Corrected".

## 4. Architecture
- `alerts.py`: `render_withdrawal` and a correction heading, fixed templates only.
- `approval.py`: `follow_up(...)`, with the same pattern as `send`: record first, then deliver one by one, saving progress. The alternative, reusing `send` with a flag, would mix two sets of rules in the most safety-critical function.
- `api.py`, `aws_store.py`, `Review.tsx`, `Public.tsx`: routes, storage and controls.

## 5. Data
New on an order: `followUp = {kind, order, reason, delivered, done}`, status `WITHDRAWN`, and `corrected: true`. A correction replaces the stored `order` when it starts. `delivered` keeps everyone who has ever received it. `version` increases with each follow-up. No migration.

## 6. Interfaces
- `POST /orders/{id}/follow-up/preview` (admin): `{kind: "WITHDRAW" | "CORRECT", order?, reason?, demo}` returns blockers, recipient count, both messages.
- `POST /orders/{id}/follow-up` (admin): the same plus `version`; sends.
- `GET /districts/{d}/status`: each entry gains `withdrawn` and `corrected`.

## 7. Security and privacy
Admin token, version check and send lock as for approve. Nothing goes out without the confirmation. No new personal data.

## 8. Performance and scale
Same limit as sending: one request, resumed by retry if it times out.

## 9. Testing
Unit tests for each row in section 3, both message languages and the public shape. Then in a browser against the live stack with a fake subscriber, and a test withdrawal to the owner's phone.

## 10. Rollout and rollback
`sam deploy`, then `publish_web.py`. To roll back, revert the commit and run both again; orders already withdrawn would need that status handled by hand.

## 11. Open questions
- None blocking.

## 12. Implementation notes
Built on 2026-12-18. One change from the first draft: withdrawing stays possible while a correction is unfinished.

Verified in headless Chrome against the live site with a fake subscriber that Telegram rejects: send, correct, withdraw, the public page at each step, and a test withdrawal. Not yet checked: successful delivery of a follow-up to a real phone.
