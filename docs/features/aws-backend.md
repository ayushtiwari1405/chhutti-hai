# Feature: AWS backend (SAM stack)

**Status:** Implemented
**Date:** 2026-12-18
**Owner:** Ayush

## 1. Goal
Run upload → review → approve → Telegram on AWS. It worked if a sample PDF uploaded from the laptop ends up as a test alert on a phone, with the bot served by a webhook. Bedrock is blocked while the new account is verified, so this must work without it.

## 2. Scope
- **In:** one SAM stack (private bucket, two tables, HTTP API, three Lambdas), Telegram webhook, `admin.py` terminal client, secrets setup script
- **Out:** web screens (separate design), user accounts, lifecycle and retention rules
- **Later:** Bedrock starts filling fields with no code change once the account is verified and `BedrockModelId` is set

## 3. User flow and behaviour
1. `admin.py upload <file> [--source-url <https url>]` gets an upload form from the API and sends the file to S3.
2. S3 triggers `extract`. It tries Bedrock. If that is refused, fails, or no model is configured, the order is saved as `NEEDS_ATTENTION` with empty fields and the warning "automatic reading unavailable".
3. `admin.py list`, then `admin.py review <orderId> [--demo]`. Same screen as `review.py`: the file link, fields, blockers, and both alerts as parents will see them. `edit` opens the fields in `$EDITOR`, which is how they are typed in while Bedrock is blocked.
4. `send` approves and delivers. `reject` closes the order.

| Case | What happens |
|---|---|
| Not a PDF, JPEG or PNG, or over 10 MB | S3 refuses the upload |
| S3 delivers the same event twice | One order: the ID comes from the S3 key and the write is conditional |
| Order changed since the preview | Approve is refused; review again |
| Two approvals at once | Only one gets the send lock |
| Some deliveries fail or the request times out | Run `send` again; only those not yet delivered get it |
| Old sample order | Only `--demo` can send it: every alert starts with the TEST line, it reaches all the district's subscribers, can be repeated, and never appears in public status |

The safety checks in `approval.py` are unchanged and run on the server.

## 4. Architecture
```
admin.py ──token──> HTTP API ──> api λ ──> Orders, Subscribers, S3, Telegram
S3 upload ──event──> extract λ ──> Bedrock (optional) ──> Orders
Telegram ──secret header──> HTTP API ──> webhook λ ──> Subscribers
parent ──> GET /orders/{id}/source ──> official URL, or a freshly signed S3 link
```
- `chhutti/handlers/{api,extract,webhook}.py`: thin Lambda entry points.
- `chhutti/aws_store.py`: DynamoDB versions of `JsonStore` and `OrderLog` with the same methods, so `bot.py` and `approval.send` are reused as they are.
- `chhutti/params.py`: reads SSM once per container.
- The review screen's printing and editing move out of `review.py` so `admin.py` shares them. `review.py` and `poll.py` keep working locally.
- Sending happens inside the approve request. Alternative: a queue and a sender Lambda. Rejected: more parts than a demo-sized list needs.
- Lambda Python 3.13, matching the local environment. Built with `sam build --use-container` (Pillow and pypdfium2 are native).

## 5. Data
**Orders** (PK `orderId`): `status`, `s3Key`, `sourceUrl` (only what the operator typed, never model output), `order` (the extracted or typed fields), `version`, `delivered`, `demoSentAt`, `sendingUntil`, `createdAt`, and `district` at the top level for the GSI (set when sending starts).

Status: `UPLOADING → PENDING_REVIEW | NEEDS_ATTENTION → APPROVED → SENT`, or `REJECTED`. `APPROVED` means sending started and can be retried.

**Subscribers**: as in `ARCHITECTURE.md`. Local test subscriptions are not migrated; send `/start` again.

## 6. Interfaces
| Route | Auth | Purpose |
|---|---|---|
| `POST /orders/upload-url` | admin | Create the order and return a presigned S3 POST |
| `GET /orders?status=` | admin | Review queue |
| `GET /orders/{id}` | admin | Order and a short-lived file link |
| `POST /orders/{id}/preview` | admin | Blockers and both alert texts for edited fields. Sends nothing |
| `POST /orders/{id}/approve` | admin | Fields, `version`, `demo` and confirmations; sends |
| `POST /orders/{id}/reject` | admin | Reject |
| `GET /orders/{id}/source` | public | Redirect to the original, only once approved or test-sent |
| `GET /districts/{d}/status` | public | Approved orders in force |
| `POST /telegram/webhook` | secret header | Subscribe / unsubscribe |

- Stack parameter: `BedrockModelId` (default empty).
- SSM SecureString: `/chhutti/telegram-token`, `/chhutti/webhook-secret`, `/chhutti/admin-token`, written from `.env` by `backend/setup_aws.py`, which also sets the webhook.
- `.env` gains `API_URL`.

## 7. Security and privacy
- Admin routes compare the `x-admin-token` header in constant time, in the Lambda.
- The webhook rejects requests without the right `X-Telegram-Bot-Api-Secret-Token`.
- Secrets are fetched at runtime; they are not in the template, environment variables or logs. Logs hold no chat IDs.
- Bucket blocks all public access. The presigned POST fixes the key, content type and size.
- Each function gets only the table, bucket, parameter and Bedrock permissions it uses.
- `sourceUrl` must be `https`. Alerts carry our stable `/source` link when none is given, never a presigned URL (those expire).
- API throttling is on, to slow token guessing.
- Model output stays data: nothing is sent without `send`.

## 8. Performance and scale
Demo scale. The account allows 10 concurrent Lambdas, so no reserved concurrency. The HTTP API ends a request after about 30 seconds, which limits one send to a modest number of subscribers; re-running continues it.

## 9. Testing
- Unit tests with fake tables, S3 and Telegram: auth on every admin route, webhook secret, each case in section 3, extraction failure.
- After deploy, by hand: `/start` on the phone, upload sample 01, edit, `--demo` send, open the alert link. This is what checks the real DynamoDB expressions and IAM.

## 10. Rollout and rollback
1. `sam build --use-container && sam deploy`
2. `setup_aws.py` stores the secrets and sets the webhook. `poll.py` stops working from here.

Back to local: `deleteWebhook`. Remove everything: empty the bucket, then `sam delete`.

## 11. Open questions
- When the account will be verified for Bedrock.

## 12. Implementation notes
Built on 2026-12-18. Differences from the plan:
- The district index sorts on `createdAt`, because an order may have no start date.
- `secrets.py` is named `params.py` to avoid confusion with Python's `secrets` module.

Verified against the deployed stack with a fake subscriber: auth, upload, S3 trigger, manual-entry fallback, preview, demo and real approve paths, version check, reject, source redirect, public status. Then verified by hand: `/start` through the webhook, and sample 01 uploaded, typed in and test-sent to a real phone.

Not yet verified: reading with Bedrock.
