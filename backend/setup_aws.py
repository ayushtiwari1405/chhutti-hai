"""After `sam deploy`: store secrets in SSM, point the bot at the webhook, save API_URL to .env.

Usage (from backend/):  .venv/bin/python setup_aws.py [stack-name]
"""

import re
import sys
from pathlib import Path

import boto3

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from chhutti import params  # noqa: E402
from chhutti.console import read_env  # noqa: E402
from chhutti.telegram import Telegram  # noqa: E402

ENV = ROOT.parent / ".env"
SECRETS = {
    "TELEGRAM_BOT_TOKEN": params.TELEGRAM_TOKEN,
    "TELEGRAM_WEBHOOK_SECRET": params.WEBHOOK_SECRET,
    "ADMIN_TOKEN": params.ADMIN_TOKEN,
}


def main():
    env = read_env(ENV)
    missing = [name for name in SECRETS if not env.get(name)]
    if missing:
        sys.exit(f"set these in .env first: {', '.join(missing)}")
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,256}", env["TELEGRAM_WEBHOOK_SECRET"]):
        sys.exit("TELEGRAM_WEBHOOK_SECRET must be 16-256 characters: letters, digits, _ or -")
    if len(env["ADMIN_TOKEN"]) < 16 or not env["ADMIN_TOKEN"].isascii():
        sys.exit("ADMIN_TOKEN must be at least 16 ASCII characters")

    secrets = dict(SECRETS)
    # only needed for automatic reading
    for name, parameter in (("GEMINI_API_KEY", params.GEMINI_KEY), ("ANTHROPIC_API_KEY", params.ANTHROPIC_KEY)):
        if env.get(name):
            secrets[name] = parameter

    session = boto3.Session(profile_name=env.get("AWS_PROFILE"), region_name=env.get("AWS_REGION", "ap-south-1"))
    stack = sys.argv[1] if len(sys.argv) > 1 else "chhutti"
    described = session.client("cloudformation").describe_stacks(StackName=stack)["Stacks"][0]
    url = next(o["OutputValue"] for o in described["Outputs"] if o["OutputKey"] == "ApiUrl")

    ssm = session.client("ssm")
    for name, parameter in secrets.items():
        ssm.put_parameter(Name=parameter, Value=env[name], Type="SecureString", Overwrite=True)
        print(f"stored {parameter}")

    Telegram(env["TELEGRAM_BOT_TOKEN"]).call(
        "setWebhook", url=f"{url}/telegram/webhook", secret_token=env["TELEGRAM_WEBHOOK_SECRET"],
        allowed_updates=["message", "callback_query"],
    )
    print("webhook set")

    lines = [line for line in ENV.read_text().splitlines() if not line.startswith("API_URL=")]
    ENV.write_text("\n".join(lines + [f"API_URL={url}"]) + "\n")
    print(f"API_URL={url}")


if __name__ == "__main__":
    main()
