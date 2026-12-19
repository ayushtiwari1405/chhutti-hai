"""Telegram webhook. Only Telegram knows the secret header."""

import base64
import hmac
import json
import os

import boto3

from .. import params
from ..aws_store import DynamoStore, Orders
from ..bot import handle
from ..telegram import Telegram


def route(event, *, secret, store, tg, orders=None):
    given = (event.get("headers") or {}).get("x-telegram-bot-api-secret-token", "")
    if not hmac.compare_digest(given.encode(), secret.encode()):
        return {"statusCode": 401}
    try:
        body = event.get("body") or ""
        if event.get("isBase64Encoded"):
            body = base64.b64decode(body)
        handle(json.loads(body), store, tg, orders)
    except Exception as error:
        # Answer 200 anyway, or Telegram keeps resending an update we can't handle.
        print(f"update failed: {type(error).__name__}")
    return {"statusCode": 200}


def handler(event, context):
    dynamo = boto3.resource("dynamodb")
    table = dynamo.Table(os.environ["SUBSCRIBERS_TABLE"])
    return route(
        event, secret=params.get(params.WEBHOOK_SECRET), store=DynamoStore(table),
        tg=Telegram(params.get(params.TELEGRAM_TOKEN)),
        orders=Orders(dynamo.Table(os.environ["ORDERS_TABLE"])),
    )
