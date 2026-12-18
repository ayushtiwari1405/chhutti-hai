# Feature: Web screens

**Status:** Implemented
**Date:** 2026-12-18
**Owner:** Ayush

## 1. Goal
The operator reviews and sends an order in the browser instead of `nano`, and a parent can see what is in force in their district. It worked if a sample order goes from upload to a phone without a terminal, and a stranger understands the public page on a phone.

## 2. Scope
- **In:** public district page, operator review screen (upload, queue, review, send, reject), hosting on Amplify
- **Out:** accounts, editing sent orders, subscribing from the web, offline support
- **Later:** filtering by class

## 3. User flow and behaviour
### Public page (`#/`)
Opens in Hindi with an English switch. Pick a district (the choice is remembered on that device). Each order in force shows its headline, dates, the rule for each class group, the note and a link to the official order, plus a link to the Telegram bot.

- No order: "We have no closure order for Lucknow. Check with your school." It never says schools are open.
- Several orders: newest issue date first, each showing its issue date, so an extension reads above the order it extends.
- Loading fails: says so and offers retry. It never falls back to "no order".

### Review screen (`#/review`)
1. Enter the admin token.
2. Upload a PDF or photo, with the official link if there is one. The screen waits while the order is `UPLOADING`.
3. Queue of orders by status.
4. Original on the left, fields on the right (stacked on a phone). The alert preview in both languages and the blockers update from the server after each change.
5. **Send** opens a confirmation showing district, subscriber count and both alerts.

| Case | What the screen does |
|---|---|
| Dates not stated | Unticked box "send without this date" |
| Order has exceptions | Note in Hindi and English, or "no note needed" |
| Old order | "Test send" switch, clearly marked; alerts show the TEST line |
| Order changed elsewhere (409) | Reload and review again |
| Some deliveries failed | Shows the count and a retry button |
| Sent or rejected | Read-only |

## 4. Architecture
- `frontend/`: React, Vite, TypeScript. Two hash routes, so no router library and no rewrite rules. No UI kit; plain CSS.
- **One source of wording:** the status API returns text already rendered by `alerts.py`, which gains a function returning headline, dates, rule lines and note; the Telegram message is built from the same parts. The alternative, formatting in TypeScript, could make the web page and Telegram disagree.
- Amplify app and branch are added to the SAM stack; `backend/publish_web.py` builds and uploads the site.

## 5. Data
No new tables. An optional `orderDate` already in the extracted fields is editable and shown publicly.

## 6. Interfaces
- `GET /districts` (public, new): district keys with Hindi and English names.
- `GET /districts/{d}/status`: each order becomes `{orderDate, effectiveFrom, effectiveTo, actions, sourceUrl, text: {hi, en}}`.
- Admin routes are unchanged.
- CORS on the API (`GET`, `POST`; headers `content-type`, `x-admin-token`) and on the bucket (`POST`), for the Amplify domain and `http://localhost:5173`.
- Build-time `VITE_API_URL` (not secret).

### Look
Plain civic notice: white page, black type, large sizes on phones. One status colour each for closed, timings and online, always with a text label. System fonts, including the device's Devanagari face.

## 7. Security and privacy
- The token is typed in and kept in `sessionStorage` (gone when the tab closes). It is never in the bundle, the URL or a log. The server checks it on every admin request, as now.
- Order fields are rendered as text only. Links must be `https`.
- No third-party scripts, fonts or analytics. The public page stores only the chosen district and language.

## 8. Performance and scale
Demo scale. Preview requests are debounced. API throttling is already on.

## 9. Testing
- Backend: unit tests for `GET /districts`, the new status shape, and that web text matches the Telegram message.
- Frontend: type check and production build.
- In a browser against the live stack: upload, review, test send, refresh on each route, phone width, both languages, console errors.

## 10. Rollout and rollback
`sam deploy`, then `publish_web.py`. To remove the site, delete the Amplify resources from the template and deploy. Terminal tools keep working.

## 11. Open questions
- Test sends never appear publicly, so with only sample orders the public page shows "no order". To show a filled page in the video we need a real order currently in force.

## 12. Implementation notes
Built on 2026-12-18 as planned; `publish_web.py` uploads from the laptop.

Verified in headless Chrome against the live site with a fake subscriber: both languages, phone width, upload from the browser, field entry, preview, confirmation, send, public page showing the order, refresh on `#/review`. Also verified there: an old sample as a test send with its exception note (absent from public status afterwards) and the retry button. Not yet checked: a photo upload, a real phone browser.
