"""Runs when a file lands in S3. A failed reading is recorded for manual entry, never raised."""

import os
from pathlib import PurePosixPath
from urllib.parse import unquote_plus

import anthropic
import boto3
from botocore.config import Config

from .. import params
from ..aws_store import Orders
from ..extraction import extract, status_for
from ..gemini import Gemini


def blank(warning: str) -> dict:
    return {
        "isSchoolOrder": True, "district": None, "effectiveFrom": None, "effectiveTo": None,
        "rules": [{"classes": "", "action": "CLOSED", "start": None, "end": None}],
        "exceptions": [], "note": None, "warnings": [warning],
    }


def make_client(model_id: str):
    # One attempt, well inside the Lambda's 120 s, so a hang is still recorded for manual entry.
    if model_id.startswith("gemini-"):
        return Gemini(params.get(params.GEMINI_KEY), timeout=25)  # tried up to 3 times
    if model_id.startswith("claude-"):
        return anthropic.Anthropic(api_key=params.get(params.ANTHROPIC_KEY), timeout=90, max_retries=0)
    return boto3.client("bedrock-runtime", config=Config(
        connect_timeout=10, read_timeout=90, retries={"total_max_attempts": 1},
    ))


def read(data: bytes, client_for, model_id: str) -> tuple[dict, str]:
    if not model_id:
        return blank("automatic reading unavailable: no model is configured"), "NEEDS_ATTENTION"
    try:
        order = extract(data, client_for(model_id), model_id)
        return order | {"note": None}, status_for(order)
    except Exception as error:
        reason = getattr(error, "response", {}).get("Error", {}).get("Code") or type(error).__name__
        print(f"extraction failed: {reason}")
        return blank(f"automatic reading unavailable: {reason}"), "NEEDS_ATTENTION"


def process(key: str, *, orders, s3, bucket, client_for, model_id):
    order_id = PurePosixPath(key).stem
    item = orders.get(order_id)
    if not item or item["s3Key"] != key or item["status"] != "UPLOADING":
        return
    data = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
    order, status = read(data, client_for, model_id)
    orders.save_extraction(order_id, order, status)


def handler(event, context):
    orders = Orders(boto3.resource("dynamodb").Table(os.environ["ORDERS_TABLE"]))
    for record in event["Records"]:
        process(
            unquote_plus(record["s3"]["object"]["key"]), orders=orders, s3=boto3.client("s3"),
            bucket=record["s3"]["bucket"]["name"], client_for=make_client, model_id=os.environ.get("MODEL_ID", ""),
        )
