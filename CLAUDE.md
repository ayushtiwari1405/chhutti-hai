# Chhutti Hai?

Turns district school-closure orders (scanned, often Hindi) into alerts parents can understand. Built for WinterHacks (WeMakeDevs x AWS), Dec 17-20, 2026.

**Deadline: Sunday Dec 20, 23:59 IST. Target submission: Sunday 19:00 IST.**

## Read first
- `docs/ARCHITECTURE.md` before structural changes (update it in the same change)
- `docs/PLAN.md` for what to build next and what to cut
- `docs/SUBMISSION.md` for what judges need

## Stack
- Backend: Python on AWS Lambda, deployed with AWS SAM (`backend/`)
- Extraction: Gemini API (free tier) by default; Claude API or Bedrock by model ID (Bedrock is blocked on this account)
- Storage: S3 (orders), DynamoDB (extractions, subscribers)
- Frontend: React + Vite + TypeScript (`frontend/`), hosted on Amplify
- Alerts: Telegram bot (no SMS, see architecture doc)

## Commands
Keep this section current as the scaffold appears.
```bash
cd backend && uv venv --python 3.13 .venv && uv pip install --python .venv/bin/python -r src/requirements.txt pytest
cd backend && .venv/bin/python -m pytest -q tests
python3 samples/fetch.py   # download the sample orders (not committed)
cd backend && .venv/bin/python spike.py <model-id>   # score a model (gemini-3.5-flash-lite) against samples/labels.json
cd backend && .venv/bin/python poll.py   # run the Telegram bot locally
cd backend && .venv/bin/python review.py 01 --demo   # review a sample order and send its alert
cd backend && sam validate --lint
cd backend && sam build --use-container   # local Python version doesn't matter
cd backend && sam deploy --stack-name chhutti --resolve-s3 --capabilities CAPABILITY_IAM --region ap-south-1
cd backend && sam deploy --stack-name chhutti --resolve-s3 --capabilities CAPABILITY_IAM --region ap-south-1 --parameter-overrides ModelId=gemini-3.5-flash-lite   # pick the reading model
cd backend && .venv/bin/python setup_aws.py   # store secrets in SSM, set the Telegram webhook, save API_URL
cd backend && .venv/bin/python admin.py upload <file>   # then: admin.py list, admin.py review <id> [--demo]
cd frontend && VITE_API_URL=$(grep '^API_URL=' ../.env | cut -d= -f2-) npm run dev
cd frontend && npm run build
cd backend && .venv/bin/python publish_web.py   # build the site and publish it to Amplify
```

## Rules for this repo
- Commit small and often. Never squash, amend published commits, or rewrite history: history that doesn't match the event dates disqualifies the team.
- Everything is written during the event. Don't copy in code from older projects.
- Credit any third-party code, data or assets in `README.md`, with its licence.
- No secrets in the repo (it will be public): AWS keys, Telegram token, admin token.
- Never send an alert that a human hasn't approved. A wrong "school closed" message is the worst failure this app has.
- Time-box: if something blocks for over 45 minutes, take the simpler path in `docs/PLAN.md`.
