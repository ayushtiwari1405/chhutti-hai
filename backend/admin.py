"""Operator client for the deployed API.  Usage (from backend/):

    .venv/bin/python admin.py upload <file> [--source-url https://...]
    .venv/bin/python admin.py list
    .venv/bin/python admin.py review <orderId> [--demo]
"""

import argparse
import json
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from chhutti import console  # noqa: E402

TYPES = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


class Api:
    def __init__(self, url, token):
        self.url, self.token = url.rstrip("/"), token

    def call(self, method, path, body=None):
        request = urllib.request.Request(
            self.url + path, method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"x-admin-token": self.token, "content-type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=35) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            try:
                detail = json.load(error)
            except ValueError:
                detail = {}
            sys.exit(f"HTTP {error.code}: {detail.get('error') or detail.get('message') or 'request failed'}")
        except (urllib.error.URLError, TimeoutError) as error:
            sys.exit(f"could not reach the API ({type(error).__name__}). A send may be partly done: review again.")


def multipart(fields: dict, data: bytes) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        for name, value in fields.items()
    ]
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="order"\r\n\r\n'.encode())
    parts.append(data + f"\r\n--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def upload(api, path: Path, source_url):
    content_type = TYPES.get(path.suffix.lower())
    if not content_type:
        sys.exit("only PDF, JPEG and PNG files")
    body = {"contentType": content_type} | ({"sourceUrl": source_url} if source_url else {})
    created = api.call("POST", "/orders/upload-url", body)
    data, header = multipart(created["upload"]["fields"], path.read_bytes())
    request = urllib.request.Request(created["upload"]["url"], data=data, headers={"content-type": header})
    try:
        urllib.request.urlopen(request, timeout=120).close()
    except urllib.error.HTTPError as error:
        sys.exit(f"upload refused: HTTP {error.code} (is the file over 10 MB?)")
    print(f"Uploaded. Order {created['orderId']}\nNext: admin.py review {created['orderId']}")


def review(api, order_id, demo):
    path = f"/orders/{order_id}"
    item = api.call("GET", path)
    order = item["order"]
    if order is None:
        sys.exit("The file is still being processed. Try again in a few seconds.")
    print(f"Status: {item['status']}    Already delivered: {item['delivered']}")
    print(f"Uploaded file (link lasts 5 minutes): {item['fileUrl']}")
    no_note_needed = False
    while True:
        seen = api.call("POST", f"{path}/preview", {"order": order, "demo": demo})
        console.show(
            order, subscribers=seen["subscribers"], blocked=seen["blockers"],
            alerts=seen["alerts"], source_url=item["sourceUrl"],
        )
        choice = input("\nType: send / edit / reject / quit > ").strip().lower()
        if choice == "quit":
            return
        if choice == "edit":
            order, no_note_needed = console.edit(order), False
        elif choice == "reject":
            api.call("POST", f"{path}/reject", {})
            print("Rejected. Nothing was sent.")
            return
        elif choice == "send":
            if seen["blockers"]:
                print("This can't be sent as it is. Use edit or reject.")
                continue
            if order.get("exceptions") and order.get("note") is None and not no_note_needed:
                note = console.ask_note()
                if note == "none":
                    no_note_needed = True
                else:
                    if note:
                        order["note"] = note
                    continue
            if not console.confirm_missing(seen["missingDates"]):
                continue
            result = api.call("POST", f"{path}/approve", {
                "order": order, "version": item["version"], "demo": demo,
                "datesConfirmed": True, "noNoteNeeded": no_note_needed,
            })
            print(f"\nDelivered to {result['delivered']}, failed for {len(result['failed'])}.")
            for error in result["failed"]:
                print(f"  - {error}")
            return


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    up = commands.add_parser("upload")
    up.add_argument("file", type=Path)
    up.add_argument("--source-url")
    commands.add_parser("list")
    rev = commands.add_parser("review")
    rev.add_argument("order_id")
    rev.add_argument("--demo", action="store_true")
    args = parser.parse_args()

    env = console.read_env(ROOT.parent / ".env")
    if not env.get("API_URL") or not env.get("ADMIN_TOKEN"):
        sys.exit("API_URL and ADMIN_TOKEN must be set in .env (run setup_aws.py)")
    api = Api(env["API_URL"], env["ADMIN_TOKEN"])

    if args.command == "upload":
        upload(api, args.file, args.source_url)
    elif args.command == "list":
        for row in api.call("GET", "/orders")["orders"]:
            print(f"{row['orderId']}  {row['status']:<16} {row['district'] or '-':<14} {row['createdAt']}")
    else:
        review(api, args.order_id, args.demo)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
