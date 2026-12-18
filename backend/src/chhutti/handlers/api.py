"""Admin and public HTTP routes. Every route not listed in PUBLIC needs the admin token."""

import base64
import hmac
import json
import os
import re
import time
import uuid
from urllib.parse import urlsplit

import boto3
from botocore.config import Config

from .. import approval, params
from ..alerts import parts, render, render_follow_up, speech
from ..aws_store import DynamoStore, Orders
from ..telegram import Telegram
from ..texts import DISTRICTS
from ..voice import Speaker

TYPES = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
FILE_LINK_SECONDS = 300
PUBLIC = {"GET /orders/{id}/source", "GET /districts", "GET /districts/{d}/status"}


class HttpError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def reply(status, body=None, headers=None):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", "cache-control": "no-store", **(headers or {})},
        "body": json.dumps(body or {}, ensure_ascii=False),
    }


def _body(event):
    raw = event.get("body") or "{}"
    try:
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw)
        data = json.loads(raw)
    except ValueError:
        raise HttpError(400, "body is not JSON") from None
    if not isinstance(data, dict):
        raise HttpError(400, "body must be a JSON object")
    return data


def _item(deps, event):
    item = deps.orders.get(event["pathParameters"]["id"])
    if item is None:
        raise HttpError(404, "no such order")
    return item


def _file_link(deps, item):
    return deps.s3.generate_presigned_url(
        "get_object", Params={"Bucket": deps.bucket, "Key": item["s3Key"]}, ExpiresIn=FILE_LINK_SECONDS
    )


def _source_url(event, item):
    """The link parents get: the official URL, or our own stable one. Never anything from the order fields."""
    return item.get("sourceUrl") or f"https://{event['requestContext']['domainName']}/orders/{item['orderId']}/source"


def _order_from(body, event, item):
    order = body.get("order")
    if not isinstance(order, dict):
        raise HttpError(400, "order is missing")
    return order | {"sourceUrl": _source_url(event, item)}


def upload_url(event, deps):
    body = _body(event)
    content_type, source = body.get("contentType"), body.get("sourceUrl")
    if content_type not in TYPES:
        raise HttpError(400, "contentType must be application/pdf, image/jpeg or image/png")
    if source is not None:
        if not isinstance(source, str) or not re.fullmatch(r"https://\S{1,2000}", source) or not urlsplit(source).netloc:
            raise HttpError(400, "sourceUrl must be an https link")
    order_id = uuid.uuid4().hex
    key = f"orders/{order_id}.{TYPES[content_type]}"
    deps.orders.create(order_id, key, source)
    upload = deps.s3.generate_presigned_post(
        deps.bucket, key,
        Fields={"Content-Type": content_type},
        Conditions=[{"Content-Type": content_type}, ["content-length-range", 1, MAX_UPLOAD_BYTES]],
        ExpiresIn=FILE_LINK_SECONDS,
    )
    return reply(201, {"orderId": order_id, "upload": upload})


def list_orders(event, deps):
    status = (event.get("queryStringParameters") or {}).get("status")
    rows = [
        {
            "orderId": i["orderId"], "status": i["status"], "createdAt": i["createdAt"],
            "district": (i["order"] or {}).get("district"),
        }
        for i in deps.orders.list(status)
    ]
    return reply(200, {"orders": rows})


def get_order(event, deps):
    item = _item(deps, event)
    return reply(200, {
        "orderId": item["orderId"], "status": item["status"], "version": item["version"],
        "order": item["order"], "delivered": len(item.get("delivered", [])),
        "sourceUrl": _source_url(event, item), "fileUrl": _file_link(deps, item),
        "followUp": _summary(item.get("followUp")),
    })


def preview(event, deps):
    """What would be sent for these fields. Sends and saves nothing."""
    item = _item(deps, event)
    body = _body(event)
    order = _order_from(body, event, item)
    demo = body.get("demo") is True
    blocked = approval.blockers(order, deps.today(), demo)
    if order.get("note") is not None and not approval.valid_note(order["note"]):
        blocked.append("the note must be written in both Hindi and English")
    district = order.get("district")
    return reply(200, {
        "blockers": blocked,
        "missingDates": approval.missing_dates(order),
        "subscribers": len(deps.store.subscribers(district)) if district in list(DISTRICTS) else 0,
        "alerts": {} if blocked else {lang: render(order, lang, demo) for lang in ("en", "hi")},
    })


def approve(event, deps):
    item = _item(deps, event)
    body = _body(event)
    order = _order_from(body, event, item)
    demo = body.get("demo") is True
    if item["status"] == "UPLOADING":
        raise HttpError(409, "the file has not been processed yet")
    if item["status"] in ("REJECTED", "WITHDRAWN"):
        raise HttpError(409, f"this order was {item['status'].lower()}")
    version = body.get("version")
    if not isinstance(version, int) or not deps.orders.lock(item["orderId"], version, deps.now()):
        raise HttpError(409, "the order changed or is being sent; review it again")
    try:
        tg = deps.telegram()
        speaker = deps.speaker(tg, lambda lang: speech("NEW", order, lang, demo=demo))
        delivered, failed = approval.send(
            item["orderId"], order, store=deps.store, tg=tg, log=deps.orders.log(), voice=speaker,
            today=deps.today(), demo=demo,
            dates_confirmed=body.get("datesConfirmed") is True,
            no_note_needed=body.get("noNoteNeeded") is True,
        )
    except approval.Refused as reason:
        raise HttpError(409, str(reason)) from None
    finally:
        deps.orders.unlock(item["orderId"])
    if demo:
        deps.orders.mark_demo_sent(item["orderId"])  # so the link in the test alert opens
    return reply(200, {
        "delivered": len(delivered), "failed": [error for _, error in failed], "audioFailed": speaker.failed,
    })


def reject(event, deps):
    item = _item(deps, event)
    if not deps.orders.reject(item["orderId"], deps.now()):
        raise HttpError(409, "this order has been sent, or is being sent")
    return reply(200, {"status": "REJECTED"})


def source(event, deps):
    item = _item(deps, event)
    if item["status"] not in ("APPROVED", "SENT", "WITHDRAWN") and not item.get("demoSentAt"):
        raise HttpError(404, "no such order")
    return reply(302, headers={"location": item.get("sourceUrl") or _file_link(deps, item)})


def _summary(follow_up):
    """What the review screen needs to know about an earlier correction or withdrawal."""
    if not follow_up:
        return None
    return {"kind": follow_up["kind"], "reason": follow_up["reason"], "done": follow_up["done"]}


def _plan(event, deps, item):
    """Work out what a follow-up would send. While one is unfinished, the stored one is what gets sent."""
    body = _body(event)
    kind, demo, reason = body.get("kind"), body.get("demo") is True, body.get("reason")
    if kind not in ("WITHDRAW", "CORRECT"):
        raise HttpError(400, "kind must be WITHDRAW or CORRECT")
    stored = item.get("followUp")
    pending = None
    if demo:
        if item["status"] in ("UPLOADING", "REJECTED"):
            raise HttpError(409, "this order can't be test sent")
        order = _order_from(body, event, item)
    else:
        if stored and not stored["done"]:
            if stored["kind"] == kind:
                pending = stored
            elif kind != "WITHDRAW" or stored["kind"] != "CORRECT":
                raise HttpError(409, "retry the unfinished follow-up first")
        if item["status"] not in ("APPROVED", "SENT") and not (pending and item["status"] == "WITHDRAWN"):
            raise HttpError(409, "only a sent order can be withdrawn or corrected")
        if pending:
            order, reason = pending["order"], pending["reason"]
        elif kind == "WITHDRAW":
            order = item["order"]
        else:
            order = _order_from(body, event, item)
    if pending:
        blocked = []  # already checked and recorded; finish telling people
    else:
        blocked = approval.follow_up_blockers(
            kind, order, reason, deps.today(), demo, body.get("noNoteNeeded") is True
        )
        if kind == "CORRECT" and not demo and order.get("district") != item["order"]["district"]:
            blocked.append("a correction can't change the district: withdraw it and upload again")
    return body, kind, demo, order, reason, pending, blocked


def _recipients(deps, item, kind, order, demo, pending):
    if demo:
        chats = deps.store.subscribers(order["district"])
    else:
        chats = list(item.get("delivered", []))
        if kind == "CORRECT":
            chats += deps.store.subscribers(order["district"])
    done = set(pending["delivered"]) if pending else set()
    return [c for c in dict.fromkeys(chats) if c not in done and deps.store.get_lang(c)]


def follow_up_preview(event, deps):
    item = _item(deps, event)
    _, kind, demo, order, reason, pending, blocked = _plan(event, deps, item)
    return reply(200, {
        "blockers": blocked,
        "missingDates": approval.missing_dates(order) if kind == "CORRECT" and not pending else [],
        "recipients": 0 if blocked else len(_recipients(deps, item, kind, order, demo, pending)),
        "pending": bool(pending),
        "alerts": {} if blocked else {
            lang: render_follow_up(kind, order, lang, reason, demo) for lang in ("en", "hi")
        },
    })


def follow_up(event, deps):
    item = _item(deps, event)
    version = _body(event).get("version")
    if not isinstance(version, int) or not deps.orders.lock(item["orderId"], version, deps.now()):
        raise HttpError(409, "the order changed or is being sent; review it again")
    order_id = item["orderId"]
    try:
        item = _item(deps, event)  # read again now that nobody else can change it
        body, kind, demo, order, reason, pending, blocked = _plan(event, deps, item)
        if kind == "CORRECT" and not pending and approval.missing_dates(order) and body.get("datesConfirmed") is not True:
            blocked.append("a date is not stated and that has not been confirmed")
        if blocked:
            raise HttpError(409, "; ".join(blocked))
        recipients = _recipients(deps, item, kind, order, demo, pending)
        record = pending or {"kind": kind, "order": order, "reason": reason, "delivered": [], "done": False}
        everyone = list(item.get("delivered", []))
        if demo:
            if not recipients:
                raise HttpError(409, f"nobody is subscribed to {order['district']}")
            deps.orders.mark_demo_sent(order_id)
        elif not pending:
            withdrawing = kind == "WITHDRAW"
            deps.orders.start_follow_up(
                order_id, record, "WITHDRAWN" if withdrawing else "SENT", order,
                corrected=not withdrawing or bool(item.get("corrected")),
            )

        def on_delivered(chat_id):
            if demo:
                return
            record["delivered"].append(chat_id)
            if chat_id not in everyone:
                everyone.append(chat_id)
            deps.orders.save_follow_up(order_id, record, everyone)

        tg = deps.telegram()
        speaker = deps.speaker(tg, lambda lang: speech(kind, order, lang, reason, demo))
        delivered, failed = approval.deliver(
            recipients, lambda lang: render_follow_up(kind, order, lang, reason, demo),
            store=deps.store, tg=tg, on_delivered=on_delivered, voice=speaker,
        )
        if not demo and not failed:
            record["done"] = True
            deps.orders.save_follow_up(order_id, record, everyone)
    finally:
        deps.orders.unlock(order_id)
    return reply(200, {
        "delivered": len(delivered), "failed": [error for _, error in failed], "audioFailed": speaker.failed,
    })


def districts(event, deps):
    return reply(200, {"districts": [{"key": key, **names} for key, names in DISTRICTS.items()]})


def district_status(event, deps):
    district = event["pathParameters"]["d"]
    if district not in DISTRICTS:
        raise HttpError(404, "unknown district")
    today = deps.today()
    found = [
        item for item in deps.orders.by_district(district)
        if item["status"] in ("APPROVED", "SENT", "WITHDRAWN") and not approval.blockers(item["order"], today)
    ]
    # Newest issue date first, so an extension reads above the order it extends.
    found.sort(key=lambda i: (str(i["order"].get("orderDate") or ""), i["createdAt"]), reverse=True)
    orders = []
    for item in found:
        order = item["order"]
        withdrawn = item["status"] == "WITHDRAWN"
        keys = ("orderDate", "effectiveFrom", "effectiveTo", "sourceUrl")
        text = {lang: parts(order, lang) for lang in ("hi", "en")}
        if withdrawn:  # never repeat what was wrong: only the dates it was about
            text = {lang: {"title": "", "dates": t["dates"], "rules": [], "note": None} for lang, t in text.items()}
        orders.append({k: order.get(k) for k in keys} | {
            "withdrawn": withdrawn,
            "corrected": bool(item.get("corrected")) and not withdrawn,
            "actions": [] if withdrawn else [rule["action"] for rule in order["rules"]],
            "text": text,
        })
    return reply(200, {"district": district, "orders": orders})


ROUTES = {
    "POST /orders/upload-url": upload_url,
    "GET /orders": list_orders,
    "GET /orders/{id}": get_order,
    "POST /orders/{id}/preview": preview,
    "POST /orders/{id}/approve": approve,
    "POST /orders/{id}/reject": reject,
    "POST /orders/{id}/follow-up/preview": follow_up_preview,
    "POST /orders/{id}/follow-up": follow_up,
    "GET /orders/{id}/source": source,
    "GET /districts": districts,
    "GET /districts/{d}/status": district_status,
}


def route(event, deps):
    key = event.get("routeKey")
    try:
        if key not in ROUTES:
            raise HttpError(404, "no such route")
        if key not in PUBLIC:
            given = (event.get("headers") or {}).get("x-admin-token", "")
            if not hmac.compare_digest(given.encode(), deps.admin_token().encode()):
                raise HttpError(401, "wrong or missing admin token")
        return ROUTES[key](event, deps)
    except HttpError as error:
        return reply(error.status, {"error": str(error)})


def s3_client():
    """Regional endpoint, so presigned links work straight away in ap-south-1."""
    region = os.environ["AWS_REGION"]
    return boto3.client(
        "s3", region_name=region, endpoint_url=f"https://s3.{region}.amazonaws.com",
        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
    )


class Deps:
    def __init__(self):
        dynamo = boto3.resource("dynamodb")
        self.orders = Orders(dynamo.Table(os.environ["ORDERS_TABLE"]))
        self.store = DynamoStore(dynamo.Table(os.environ["SUBSCRIBERS_TABLE"]))
        self.s3 = s3_client()
        self.bucket = os.environ["BUCKET"]

    def admin_token(self):
        return params.get(params.ADMIN_TOKEN)

    def telegram(self):
        return Telegram(params.get(params.TELEGRAM_TOKEN))

    def speaker(self, tg, text_for):
        polly = boto3.client("polly", config=Config(connect_timeout=3, read_timeout=6, retries={"total_max_attempts": 1}))
        return Speaker(polly, tg, text_for)

    def today(self):
        return approval.today_ist()

    def now(self):
        return int(time.time())


_deps = None


def handler(event, context):
    global _deps
    _deps = _deps or Deps()
    return route(event, _deps)
