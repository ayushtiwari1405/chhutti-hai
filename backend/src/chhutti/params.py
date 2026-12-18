"""Secrets from SSM Parameter Store, read once per Lambda container."""

from functools import lru_cache

import boto3

TELEGRAM_TOKEN = "/chhutti/telegram-token"
WEBHOOK_SECRET = "/chhutti/webhook-secret"
ADMIN_TOKEN = "/chhutti/admin-token"
ANTHROPIC_KEY = "/chhutti/anthropic-key"
GEMINI_KEY = "/chhutti/gemini-key"


@lru_cache
def get(name: str) -> str:
    return boto3.client("ssm").get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]
