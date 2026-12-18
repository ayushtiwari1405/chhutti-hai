"""Review an order and alert its district's subscribers.

Usage (from backend/):  .venv/bin/python review.py <sample-number> [--demo]
"""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SAMPLES = ROOT.parent / "samples"
sys.path.insert(0, str(ROOT / "src"))
from chhutti import approval, console  # noqa: E402
from chhutti.alerts import render  # noqa: E402
from chhutti.store import JsonStore  # noqa: E402
from chhutti.telegram import Telegram  # noqa: E402


def load_sample(number: str):
    """Until Bedrock is available, the 'extraction' is the checked answer for that sample."""
    labels = json.loads((SAMPLES / "labels.json").read_text())
    names = [n for n in labels if n.startswith(f"{number.zfill(2)}-")]
    if not names:
        sys.exit(f"no sample numbered {number}")
    name = names[0]
    spec = importlib.util.spec_from_file_location("fetch", SAMPLES / "fetch.py")
    fetch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fetch)
    order = {k: v for k, v in labels[name].items() if k != "note"}
    order.setdefault("exceptions", [])
    order["note"] = None
    order["sourceUrl"] = fetch.FILES[name][0]
    return name, order


def main():
    args = [a for a in sys.argv[1:] if a != "--demo"]
    demo = "--demo" in sys.argv
    if len(args) != 1 or not args[0].isdigit():
        sys.exit(__doc__)
    order_id, order = load_sample(args[0])

    token = console.read_env(ROOT.parent / ".env").get("TELEGRAM_BOT_TOKEN")
    if not token:
        sys.exit("TELEGRAM_BOT_TOKEN is not set in .env")
    tg = Telegram(token)
    store = JsonStore(ROOT / ".subscribers.local.json")
    log = approval.OrderLog(ROOT / ".orders.local.json")

    record = None if demo else log.get(order_id)
    if record and record["status"] != "APPROVED":
        sys.exit(f"{order_id} is already {record['status']}.")
    if record:
        order = record["order"]
        print(f"This order was partly sent ({len(record['delivered'])} delivered). 'send' retries the rest.")

    no_note_needed = bool(record)
    while True:
        today = approval.today_ist()
        blocked = approval.blockers(order, today, demo)
        district = order.get("district")
        count = len(store.subscribers(district)) if isinstance(district, str) else 0
        alerts = {} if blocked else {lang: render(order, lang, demo) for lang in ("en", "hi")}
        console.show(order, subscribers=count, blocked=blocked, alerts=alerts, source_url=order["sourceUrl"])
        choice = input("\nType: send / edit / reject / quit > ").strip().lower()
        if choice == "quit":
            return
        if choice == "edit":
            order, no_note_needed = console.edit(order), False
        elif choice == "reject":
            if not demo:
                log.put(order_id, {"status": "REJECTED", "order": order, "delivered": []})
            print("Rejected. Nothing was sent.")
            return
        elif choice == "send":
            if blocked:
                print("This can't be sent as it is. Use edit or reject.")
                continue
            if order.get("exceptions") and order.get("note") is None and not no_note_needed:
                note = console.ask_note()
                if note == "none":
                    no_note_needed = True
                else:
                    if note:
                        order["note"] = note
                    continue  # show the alerts again, with the note, before sending
            confirmed = console.confirm_missing(approval.missing_dates(order))
            if not confirmed:
                continue
            try:
                delivered, failed = approval.send(
                    order_id, order, store=store, tg=tg, log=log, today=today, demo=demo,
                    dates_confirmed=confirmed, no_note_needed=no_note_needed,
                )
            except approval.Refused as reason:
                print(f"Not sent: {reason}")
                continue
            print(f"\nDelivered to {len(delivered)}, failed for {len(failed)}.")
            for _, error in failed:
                print(f"  - {error}")
            return


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
