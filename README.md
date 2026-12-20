# Chhutti Hai?

> Is school closed tomorrow? Get the answer from the actual government order, in your language.

Built during WinterHacks (WeMakeDevs x AWS), Dec 17-20, 2026.

## The problem
During north Indian cold waves, District Magistrates close schools or change timings at short notice. The order is usually a scanned Hindi PDF, and parents hear about it through forwarded WhatsApp messages that may be old, fake or for another district.

## Who it's for
Parents and students in affected districts.

## How it works
1. An operator uploads the official order (PDF or photo) in the browser.
2. A Lambda function sends the pages to a multimodal model (Gemini 3.5 Flash-Lite), which extracts district, classes, dates and new timings. If that fails, the operator types the fields in.
3. The operator checks the fields beside the original, sees both alerts exactly as parents will, and confirms.
4. Subscribers to that district get the alert on Telegram in Hindi or English, with a link to the source order. Each alert also arrives as a voice message, made with Amazon Polly. The public page shows the same wording.

**Reading accuracy:** on 11 real orders from Uttar Pradesh districts, district, dates and classes were all correct for 9 of the 10 school orders, and the one non-school document was rejected. The miss read "up to class 12" as "Nursery to 12". This is a small set, and a person checks every order before anything is sent. Reproduce it with `backend/spike.py gemini-3.5-flash-lite`.

**Why not Amazon Bedrock:** that was the plan, but Bedrock calls are refused on our new AWS account (`Operation not allowed`). The code still supports it: set a Bedrock model ID instead.

### Safety
A wrong "school closed" message is the worst thing this app could do, so:
- Nothing is sent until a person confirms it.
- Alert text comes from fixed templates, never from a model.
- Expired orders can't be sent, except as a clearly labelled test.
- Orders with exceptions need a note to parents, or an explicit "no note needed".
- Got a forwarded message? Send it to the bot and it shows the approved orders in force for that district, to compare. It gives no true/false verdict, and the message is not stored or sent to any model.
- A wrong alert can be corrected or withdrawn: everyone who received it is told, and the public page changes at once.
- The public page never claims schools are open; it only says whether it has an order.

## Where AWS fits
```mermaid
flowchart LR
    O[Operator] --> W[Amplify site]
    P[Parent] --> W
    W --> A[API Gateway] --> F[Lambda: api]
    O -->|presigned upload| S[(S3)]
    S --> E[Lambda: extract] -.-> G[Gemini API]
    E --> D[(DynamoDB)]
    F --> D
    F --> T[Telegram]
    T --> P
    T -->|webhook| H[Lambda: webhook] --> D
```

| Service | Used for |
|---|---|
| Lambda (Python 3.13) | API, order reading, Telegram webhook |
| API Gateway (HTTP API) | Routes, CORS, throttling |
| S3 | Private bucket for uploaded orders, presigned upload and download |
| DynamoDB | Orders and subscribers |
| Polly | Speaking each alert in Hindi or English as a Telegram voice message |
| SSM Parameter Store | Bot token, webhook secret and admin token |
| Amplify Hosting | The website |
| SAM / CloudFormation | The whole stack in one template, [backend/template.yaml](backend/template.yaml) |
| Bedrock | Supported for reading orders, but blocked on our account, so the live app uses the Gemini API (not an AWS service) |

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Run it
You need an AWS account with credentials configured, AWS SAM CLI, Docker, [uv](https://docs.astral.sh/uv/), Node 20.19 or newer, and a Telegram bot token from [@BotFather](https://t.me/BotFather).

```bash
cp .env.example .env    # fill in AWS_PROFILE, AWS_REGION, TELEGRAM_BOT_TOKEN,
                        # TELEGRAM_WEBHOOK_SECRET and ADMIN_TOKEN (two long random strings)
export AWS_PROFILE=<your profile> AWS_REGION=ap-south-1

cd backend
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -r src/requirements.txt pytest
.venv/bin/python -m pytest -q tests

sam build --use-container
sam deploy --stack-name chhutti --resolve-s3 --capabilities CAPABILITY_IAM
.venv/bin/python setup_aws.py          # stores the secrets and sets the Telegram webhook

(cd ../frontend && npm ci)
.venv/bin/python publish_web.py        # prints the site address
```

Open the site's `#/review` page and enter your `ADMIN_TOKEN`. To try it with real orders, run `python3 samples/fetch.py` from the repo root and upload a file from `samples/`. The samples are old, so tick **Test send**.

Orders are read automatically once `GEMINI_API_KEY` is in `.env` before you run `setup_aws.py` (a free key from [Google AI Studio](https://aistudio.google.com)). Without it, you type the fields in. To use another reader, redeploy with `--parameter-overrides ModelId=<claude-... or Bedrock model ID>`; a Claude ID needs `ANTHROPIC_API_KEY`.

To remove everything, empty the `chhutti-orders-*` bucket, then run `sam delete --stack-name chhutti`.

## Demo
- Video: _TBD_
- Live: https://main.d3kvia2p3suyt0.amplifyapp.com
- Telegram bot: https://t.me/chutti_hai_alerts_bot

## AI tools used
- Claude Code (planning, coding, testing and documentation)
- Google Gemini API, at runtime, to read uploaded orders
- Amazon Polly, for the voice messages in the app
- Gemini text-to-speech, for the demo video narration

## Credits and licences
- Libraries: [React](https://react.dev) and [Vite](https://vite.dev) (MIT), [TypeScript](https://www.typescriptlang.org) (Apache-2.0), [boto3](https://github.com/boto/boto3) (Apache-2.0), [anthropic](https://github.com/anthropics/anthropic-sdk-python) (Apache-2.0), [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) (Apache-2.0 or BSD-3-Clause), [Pillow](https://python-pillow.org) (MIT-CMU), [pytest](https://pytest.org) (MIT, tests only).
- Sample orders in `samples/` are public documents from Uttar Pradesh district websites, downloaded with `python3 samples/fetch.py` and not redistributed here. Sources are listed in [samples/SOURCES.md](samples/SOURCES.md).

## Licence
[MIT](LICENSE). The sample orders are government documents and are not covered by it.
