"""DynamoDB versions of the local stores. Method names match, so bot.py and approval.send don't care."""

import json
from datetime import datetime, timezone

from boto3.dynamodb.conditions import Attr, Key

from .texts import DISTRICTS

CHAT = "#chat"
LOCK_SECONDS = 35  # longer than the API Lambda's timeout


def _all(method, **kwargs):
    while True:
        page = method(**kwargs)
        yield from page["Items"]
        if "LastEvaluatedKey" not in page:
            return
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DynamoStore:
    """Subscribers: PK district, SK chatId. A chat's language is stored under district '#chat'."""

    def __init__(self, table):
        self.table = table

    def _item(self, district, chat_id):
        return self.table.get_item(Key={"district": district, "chatId": chat_id}, ConsistentRead=True).get("Item")

    def get_lang(self, chat_id):
        return (self._item(CHAT, chat_id) or {}).get("lang")

    def set_lang(self, chat_id, lang):
        self.table.put_item(Item={"district": CHAT, "chatId": chat_id, "lang": lang})

    def districts_for(self, chat_id):
        return {d for d in DISTRICTS if self._item(d, chat_id)}

    def set_subscribed(self, chat_id, district, subscribed):
        key = {"district": district, "chatId": chat_id}
        if subscribed:
            self.table.put_item(Item=key)
        else:
            self.table.delete_item(Key=key)

    def subscribers(self, district):
        items = _all(self.table.query, KeyConditionExpression=Key("district").eq(district), ConsistentRead=True)
        return [item["chatId"] for item in items]

    def forget(self, chat_id):
        for district in (CHAT, *DISTRICTS):
            self.table.delete_item(Key={"district": district, "chatId": chat_id})


class Orders:
    """Orders: PK orderId. The fields are kept as JSON text in orderJson."""

    def __init__(self, table):
        self.table = table

    @staticmethod
    def _load(item):
        if item is None:
            return None
        item["order"] = json.loads(item.pop("orderJson", "null"))
        item["followUp"] = json.loads(item.pop("followUpJson", "null"))
        item["version"] = int(item["version"])
        return item

    def _try(self, **kwargs) -> bool:
        """Run a conditional update. False if the condition did not hold."""
        try:
            self.table.update_item(**kwargs)
        except self.table.meta.client.exceptions.ConditionalCheckFailedException:
            return False
        return True

    def create(self, order_id, s3_key, source_url):
        item = {"orderId": order_id, "s3Key": s3_key, "status": "UPLOADING", "version": 1, "createdAt": now_iso()}
        if source_url:
            item["sourceUrl"] = source_url
        self.table.put_item(Item=item, ConditionExpression=Attr("orderId").not_exists())

    def get(self, order_id):
        return self._load(self.table.get_item(Key={"orderId": order_id}, ConsistentRead=True).get("Item"))

    def list(self, status=None):
        kwargs = {"FilterExpression": Attr("status").eq(status)} if status else {}
        items = [self._load(i) for i in _all(self.table.scan, **kwargs)]
        return sorted(items, key=lambda i: i["createdAt"], reverse=True)

    def by_district(self, district):
        items = _all(self.table.query, IndexName="district", KeyConditionExpression=Key("district").eq(district))
        return [self._load(i) for i in items]

    def save_extraction(self, order_id, order, status) -> bool:
        return self._try(
            Key={"orderId": order_id},
            UpdateExpression="SET #s = :s, orderJson = :o ADD #v :one",
            ConditionExpression="#s = :uploading",
            ExpressionAttributeNames={"#s": "status", "#v": "version"},
            ExpressionAttributeValues={
                ":s": status, ":o": json.dumps(order, ensure_ascii=False), ":one": 1, ":uploading": "UPLOADING",
            },
        )

    def lock(self, order_id, version, now: int) -> bool:
        """Claim the order for one sender. Fails if it changed since the preview or is being sent."""
        return self._try(
            Key={"orderId": order_id},
            UpdateExpression="SET sendingUntil = :until",
            ConditionExpression="#v = :v AND (attribute_not_exists(sendingUntil) OR sendingUntil < :now)",
            ExpressionAttributeNames={"#v": "version"},
            ExpressionAttributeValues={":v": version, ":now": now, ":until": now + LOCK_SECONDS},
        )

    def unlock(self, order_id):
        self.table.update_item(Key={"orderId": order_id}, UpdateExpression="REMOVE sendingUntil")

    def mark_demo_sent(self, order_id):
        self.table.update_item(
            Key={"orderId": order_id}, UpdateExpression="SET demoSentAt = :t",
            ExpressionAttributeValues={":t": now_iso()},
        )

    def reject(self, order_id, now: int) -> bool:
        return self._try(
            Key={"orderId": order_id},
            UpdateExpression="SET #s = :rejected ADD #v :one",
            ConditionExpression=(
                "attribute_exists(orderId) AND NOT #s IN (:approved, :sent, :withdrawn) "
                "AND (attribute_not_exists(sendingUntil) OR sendingUntil < :now)"
            ),
            ExpressionAttributeNames={"#s": "status", "#v": "version"},
            ExpressionAttributeValues={
                ":rejected": "REJECTED", ":approved": "APPROVED", ":sent": "SENT", ":withdrawn": "WITHDRAWN",
                ":one": 1, ":now": now,
            },
        )

    def start_follow_up(self, order_id, follow_up, status, order, corrected):
        """Record a correction or withdrawal before anything goes out, so the public page changes first."""
        self.table.update_item(
            Key={"orderId": order_id},
            UpdateExpression="SET #s = :s, orderJson = :o, followUpJson = :f, corrected = :c ADD #v :one",
            ExpressionAttributeNames={"#s": "status", "#v": "version"},
            ExpressionAttributeValues={
                ":s": status, ":o": json.dumps(order, ensure_ascii=False),
                ":f": json.dumps(follow_up, ensure_ascii=False), ":c": corrected, ":one": 1,
            },
        )

    def save_follow_up(self, order_id, follow_up, delivered):
        self.table.update_item(
            Key={"orderId": order_id},
            UpdateExpression="SET followUpJson = :f, delivered = :d",
            ExpressionAttributeValues={":f": json.dumps(follow_up, ensure_ascii=False), ":d": delivered},
        )

    # --- the log interface approval.send uses

    def log(self):
        return _Log(self)

    def save_delivery(self, order_id, status, order, delivered):
        values = {":s": status, ":o": json.dumps(order, ensure_ascii=False), ":d": delivered,
                  ":district": order["district"], ":sent": "SENT", ":rejected": "REJECTED", ":withdrawn": "WITHDRAWN"}
        ok = self._try(
            Key={"orderId": order_id},
            UpdateExpression="SET #s = :s, orderJson = :o, delivered = :d, district = :district",
            ConditionExpression="NOT #s IN (:sent, :rejected, :withdrawn)",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues=values,
        )
        if not ok:
            raise RuntimeError("order was already sent or rejected")


class _Log:
    def __init__(self, orders):
        self.orders = orders

    def get(self, order_id):
        item = self.orders.get(order_id)
        if not item or item["status"] not in ("APPROVED", "SENT", "REJECTED", "WITHDRAWN"):
            return None
        return {"status": item["status"], "order": item["order"], "delivered": item.get("delivered", [])}

    def put(self, order_id, record):
        self.orders.save_delivery(order_id, record["status"], record["order"], record["delivered"])
