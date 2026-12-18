# Chhutti Hai?

> Is school closed tomorrow? Get the answer from the actual government order, in your language.

Built during WinterHacks (WeMakeDevs x AWS), Dec 17-20, 2026.

## The problem
During north Indian cold waves, District Magistrates close schools or change timings at short notice. The order is usually a scanned Hindi PDF, and parents hear about it through forwarded WhatsApp messages that may be old, fake or for another district.

## Who it's for
Parents and students in affected districts.

## How it works
1. An operator uploads the official order (PDF or photo) in the browser.
2. A Lambda function reads it with a multimodal model on Amazon Bedrock, extracting district, classes, dates and new timings. If that fails or no model is configured, the operator types the fields in.
3. The operator checks the fields beside the original, sees both alerts exactly as parents will, and confirms.
4. Subscribers to that district get the alert on Telegram in Hindi or English, with a link to the source order. The public page shows the same wording.

**Current state:** Bedrock calls are refused on our new AWS account (`Operation not allowed`), so the deployed app runs with manual entry. The reading code is written and unit-tested against a fake model client, but we have not been able to run it against Bedrock or measure its accuracy.

### Safety
A wrong "school closed" message is the worst thing this app could do, so:
- Nothing is sent until a person confirms it.
- Alert text comes from fixed templates, never from a model.
- Expired orders can't be sent, except as a clearly labelled test.
- Orders with exceptions need a note to parents, or an explicit "no note needed".
- The public page never claims schools are open; it only says whether it has an order.

## Where AWS fits
```mermaid
flowchart LR
    O[Operator] --> W[Amplify site]
    P[Parent] --> W
    W --> A[API Gateway] --> F[Lambda: api]
    O -->|presigned upload| S[(S3)]
    S --> E[Lambda: extract] -.-> B[Bedrock]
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
| SSM Parameter Store | Bot token, webhook secret and admin token |
| Amplify Hosting | The website |
| SAM / CloudFormation | The whole stack in one template, [backend/template.yaml](backend/template.yaml) |
| Bedrock | Reading scanned orders (built, currently blocked on our account) |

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

To turn on automatic reading, redeploy with `--parameter-overrides ModelId=claude-opus-5-5` after putting `ANTHROPIC_API_KEY` in `.env` and rerunning `setup_aws.py`. A Bedrock model or inference profile ID works too, as `ModelId=<ID>`.

To remove everything, empty the `chhutti-orders-*` bucket, then run `sam delete --stack-name chhutti`.

## Demo
- Video: _TBD_
- Live: https://main.d3kvia2p3suyt0.amplifyapp.com
- Telegram bot: https://t.me/chutti_hai_alerts_bot

## AI tools used
- Claude Code (planning, coding, testing and documentation)

## Credits and licences
- Libraries: [React](https://react.dev) and [Vite](https://vite.dev) (MIT), [TypeScript](https://www.typescriptlang.org) (Apache-2.0), [boto3](https://github.com/boto/boto3) (Apache-2.0), [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) (Apache-2.0 or BSD-3-Clause), [Pillow](https://python-pillow.org) (MIT-CMU), [pytest](https://pytest.org) (MIT, tests only).
- Sample orders in `samples/` are public documents from Uttar Pradesh district websites, downloaded with `python3 samples/fetch.py` and not redistributed here. Sources are listed in [samples/SOURCES.md](samples/SOURCES.md).
