# Chhutti Hai?

> Is school closed tomorrow? Get the answer from the actual government order, in your language.

Built during WinterHacks (WeMakeDevs x AWS), Dec 17-20, 2026.

## The problem
During north Indian cold waves, District Magistrates close schools or change timings at short notice. The order is usually a scanned Hindi PDF, and parents hear about it through forwarded WhatsApp messages that may be old, fake or for another district.

## Who it's for
Parents and students in affected districts.

## How it works
1. An operator uploads the official order (PDF or photo).
2. A multimodal model on Amazon Bedrock extracts district, classes, dates and new timings.
3. The operator checks the extraction against the original and approves it.
4. Subscribers to that district get an alert in Hindi or English, with a link to the source order.

## Where AWS fits
_To fill in as each piece ships. Planned: Bedrock, Lambda, API Gateway, S3, DynamoDB, Amplify, SAM._

## Run it
_To fill in on Saturday. Development setup is in [docs/SETUP.md](docs/SETUP.md)._

## Demo
- Video: _TBD_
- Live: https://main.d3kvia2p3suyt0.amplifyapp.com
- Telegram bot: https://t.me/chutti_hai_alerts_bot

## AI tools used
- Claude Code (planning and coding)
- _Add any others as they are used_

## Credits and licences
- Libraries: [React](https://react.dev) and [Vite](https://vite.dev) (MIT), [TypeScript](https://www.typescriptlang.org) (Apache-2.0), [boto3](https://github.com/boto/boto3) (Apache-2.0), [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) (Apache-2.0 or BSD-3-Clause), [Pillow](https://python-pillow.org) (MIT-CMU), [pytest](https://pytest.org) (MIT, tests only).
- Sample orders in `samples/` are public documents from Uttar Pradesh district websites, downloaded with `python3 samples/fetch.py` and not redistributed here. Sources are listed in [samples/SOURCES.md](samples/SOURCES.md).
