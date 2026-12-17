# Setup

Target: about 45 minutes. Machine: Ubuntu x86_64. Already installed: git, gh, Docker, Node 20, Python 3.14. Missing: AWS CLI, SAM CLI.

## 1. AWS account
- [ ] Sign up or sign in at https://aws.amazon.com (new accounts get up to $200 in credits)
- [ ] Enable MFA on root. Don't create root access keys
- [ ] Billing → Budgets → create a $10 alert **before deploying anything**
- [ ] If credits look short: https://www.wemakedevs.org/forms/winter-hacks-credits-request

## 2. AWS CLI v2
```bash
mkdir -p ~/Downloads/awscli-install && cd ~/Downloads/awscli-install
curl -fLO https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip
unzip awscli-exe-linux-x86_64.zip
sudo ./aws/install
aws --version
```

## 3. SAM CLI
```bash
mkdir -p ~/Downloads/sam-install && cd ~/Downloads/sam-install
curl -fLO https://github.com/aws/aws-sam-cli/releases/latest/download/aws-sam-cli-linux-x86_64.zip
unzip aws-sam-cli-linux-x86_64.zip -d sam
sudo ./sam/install
sam --version
```

## 4. Credentials
If you have IAM Identity Center:
```bash
aws configure sso --profile chhutti
aws sso login --profile chhutti
```
Otherwise create an IAM user for this project (with MFA on the console) and run `aws configure --profile chhutti`. It needs rights for CloudFormation, IAM roles, Lambda, API Gateway, S3, DynamoDB, SSM and Bedrock. Delete its keys after the hackathon.

Then:
```bash
export AWS_PROFILE=chhutti AWS_REGION=ap-south-1
aws sts get-caller-identity
```

## 5. Bedrock smoke test (the risky one, do it first thing)
List what reads images in your region:
```bash
aws bedrock list-foundation-models --region $AWS_REGION \
  --query "modelSummaries[?contains(inputModalities,'IMAGE')].[modelId,inferenceTypesSupported]" --output table
aws bedrock list-inference-profiles --region $AWS_REGION \
  --query "inferenceProfileSummaries[].inferenceProfileId" --output table
```
Pick one (try a Claude model and an Amazon Nova model) and call it:
```bash
aws bedrock-runtime converse --region $AWS_REGION --model-id <ID> \
  --messages '[{"role":"user","content":[{"text":"Reply with OK"}]}]'
```
- Listed as `INFERENCE_PROFILE` only → use the matching profile ID from the second command.
- Access denied → check the Bedrock console for a use-case form or Marketplace/payment requirement ([docs](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html)). If it won't clear quickly, try Nova or another region.

Put the working ID in `.env` as `BEDROCK_MODEL_ID`.

## 6. Telegram bot
- [ ] Message [@BotFather](https://t.me/BotFather) → `/newbot` → save the token
- [ ] Don't paste the token into chat or code. It goes in `.env` locally and SSM when deployed

## 7. Local config
```bash
cp .env.example .env   # then fill it in
```

## 8. Public repo
Must be public for submission, with history starting inside the event window.
```bash
gh auth status
gh repo create chhutti-hai --public --source=. --remote=origin --push
```

## Ready when
- [ ] `aws sts get-caller-identity` shows your non-root identity
- [ ] A Bedrock `converse` call returns text
- [ ] `sam --version` works
- [ ] You have a bot token
- [ ] The repo is on GitHub
