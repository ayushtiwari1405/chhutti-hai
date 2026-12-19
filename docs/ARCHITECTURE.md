# Architecture

## Flow

```mermaid
flowchart TD
    A[Operator uploads order<br/>PDF or photo] -->|presigned URL| B[(S3: orders)]
    B --> C[Lambda: extract]
    C -->|page images| D[Multimodal model: Gemini API]
    D -->|structured JSON| C
    C --> E{Schema valid and<br/>fields present?}
    E -->|yes| F[(DynamoDB: PENDING_REVIEW)]
    E -->|no / unclear| G[(DynamoDB: NEEDS_ATTENTION)]
    F --> H[Review screen<br/>original beside extraction]
    G --> H
    H -->|operator approves| I[Lambda: notify]
    I --> J[(DynamoDB: subscribers<br/>by district)]
    I --> K[Telegram Bot API]
    K --> L[Parent's phone]
```

## Components

| Piece | Choice | Why |
|---|---|---|
| Infra | AWS SAM, one stack | One command to deploy |
| API | API Gateway HTTP API + Lambda (Python) | No servers |
| Extraction | Gemini API (`gemini-3.5-flash-lite`); Claude API or Bedrock by changing the `ModelId` parameter | Reads Hindi scans directly, no separate OCR step. Gemini because Bedrock is refused on our new account and it has a free tier |
| Files | S3, private bucket, presigned URLs | Keeps uploads off the API path |
| Voice | Amazon Polly (Kajal, `hi-IN` / `en-IN`) | Each alert is also sent as a voice message; a failure never affects the text |
| Data | DynamoDB, on-demand | Tiny, predictable access patterns |
| Frontend | React + Vite + TS on Amplify Hosting | Fast to build and deploy |
| Alerts | Telegram bot webhook | SMS to Indian numbers needs TRAI DLT registration, which won't clear in 3 days. SNS email is the fallback |

Take the Lambda runtime from the [current supported runtimes](https://docs.aws.amazon.com/lambda/latest/dg/lambda-runtimes.html), and the model ID from the spike in `SETUP.md`. Don't assume either.

## Data model

**Orders**: PK `orderId`
```json
{
  "orderId": "ulid",
  "status": "PENDING_REVIEW | NEEDS_ATTENTION | APPROVED | REJECTED",
  "s3Key": "orders/<id>.pdf",
  "district": "Lucknow",
  "state": "Uttar Pradesh",
  "orderDate": "2026-12-17",
  "effectiveFrom": "2026-12-18",
  "effectiveTo": "2026-12-20",
  "rules": [
    {"classes": "1-8", "action": "CLOSED"},
    {"classes": "9-12", "action": "ONLINE", "start": "10:00", "end": "15:00"}
  ],
  "appliesTo": "all boards, government and private",
  "issuer": "District Magistrate, Lucknow",
  "exceptions": ["council schools are not covered"],
  "warnings": ["end date is handwritten"],
  "note": {"hi": "...", "en": "..."},
  "sourceUrl": "https://...",
  "createdAt": "ISO-8601"
}
```
`action` is one of `CLOSED`, `TIMING_CHANGE`, `ONLINE`. For `ONLINE`, `start`/`end` are the in-person fallback hours (real orders say "online where possible, otherwise 10 to 3"), or null.

GSI: `district` + `createdAt`, for "what's in force in my district?". `district` is set when sending starts, so only sent orders are indexed.

The extracted or typed fields are stored as JSON text (`orderJson`). Status goes `UPLOADING → PENDING_REVIEW | NEEDS_ATTENTION → APPROVED (sending) → SENT`, or `REJECTED`. A sent order can be corrected (stays `SENT`) or `WITHDRAWN`; `followUp` records who has been told. `version` and a `sendingUntil` lock stop double sends.

**Subscribers**: PK `district`, SK `chatId`
One item per followed district, plus one item per chat for its language. A chat can follow several districts.
```json
{"district": "Lucknow", "chatId": "123456"}
{"district": "#chat", "chatId": "123456", "lang": "hi"}
```

## API

| Route | Auth | Purpose |
|---|---|---|
| `GET /districts` | public | District names in Hindi and English |
| `GET /districts/{d}/status` | public | Approved orders in force, with wording rendered by `alerts.py` |
| `POST /orders/upload-url` | admin | Presigned S3 upload |
| `GET /orders?status=` | admin | Review queue |
| `GET /orders/{id}` | admin | Order and a short-lived file link |
| `POST /orders/{id}/preview` | admin | Blockers and alert texts; sends nothing |
| `GET /orders/{id}/source` | public | Redirect to the original, once approved or test-sent |
| `POST /orders/{id}/approve` | admin | Approve (with edits) and notify |
| `POST /orders/{id}/reject` | admin | Reject |
| `POST /orders/{id}/follow-up/preview` | admin | Correction or withdrawal messages; sends nothing |
| `POST /orders/{id}/follow-up` | admin | Correct or withdraw a sent order |
| `POST /telegram/webhook` | Telegram secret header | Subscribe / unsubscribe; answer forwarded messages |

## Failure handling
- PDF pages are rasterized (pypdfium2) and sent as images: the orders are scans with no text layer. Only the first 5 pages are read, with a warning if there are more.
- The model reports `isSchoolOrder`. Cold-wave letters that don't change anything for schools → `NEEDS_ATTENTION`.
- Model output is validated against a schema. Invalid or missing district/dates/classes → `NEEDS_ATTENTION`.
- Nothing is sent before human approval. Orders with `exceptions` need a reviewer's note in both languages (or an explicit waiver). Expired orders, and open-ended orders that started over 30 days ago, can't be sent outside demo mode. Checks live in `approval.py`; alert text comes from fixed templates in `alerts.py`, never from the model.
- Don't rely on a model's self-reported confidence.
- Missing values stay null. The prompt forbids guessing dates or classes.
- Approve is idempotent (conditional write on status), so a double click doesn't alert twice.
- Every alert links to the original order.
- If the model call is refused, fails or isn't configured, the order is saved as `NEEDS_ATTENTION` with empty fields and the operator types them in with `backend/admin.py`.

## Checking a forwarded message
A non-command message to the bot is answered with the approved orders in force for the districts it names (or else the followed ones), using the same filter as the public page and the same fixed templates. No model and no verdict; the message is not stored, logged or repeated. Code: `forward.py`.

## Security
- Admin routes check a token server-side. It is never built into the frontend bundle; the operator types it in.
- Order images are sent to the model provider (Google, on the free tier, which may use them to improve its products). They are public government orders; nothing about parents is sent.
- Model API keys, Telegram token, webhook secret and admin token are SSM SecureStrings, read by the Lambdas at runtime.
- Webhook verifies `X-Telegram-Bot-Api-Secret-Token`.
- Restrict upload content type and size.
- Uploaded documents are untrusted input to the model: its output is data only and triggers no actions.
- Alerts link to the official URL the operator typed, or else to our stable `/orders/{id}/source`, which signs a fresh short-lived S3 URL on each click.

## Out of scope
Scraping district websites, SMS/WhatsApp, user accounts, native apps.
