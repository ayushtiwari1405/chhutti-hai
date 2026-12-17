"""Review an order and alert its district's subscribers.

Usage (from backend/):  .venv/bin/python review.py <sample-number> [--demo]
"""

import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SAMPLES = ROOT.parent / "samples"
sys.path.insert(0, str(ROOT / "src"))
from chhutti import approval  # noqa: E402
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


def show(order, subscribers, blocked, demo):
    print("\n" + "=" * 60)
    if order.get("isSchoolOrder") is True:
        print(f"District:    {order.get('district')}    Subscribers: {subscribers}")
        print(f"Dates:       {order.get('effectiveFrom') or 'not stated'}  to  {order.get('effectiveTo') or 'not stated'}")
        for r in order.get("rules") or []:
            if isinstance(r, dict):
                times = f"  {r.get('start')}-{r.get('end')}" if r.get("start") else ""
                print(f"Rule:        {r.get('classes')}  {r.get('action')}{times}")
        for e in order.get("exceptions") or []:
            print(f"Exception:   {e}")
    for w in order.get("warnings") or []:
        print(f"Warning:     {w}")
    print(f"Source:      {order['sourceUrl']}")
    if blocked:
        print("\nCANNOT SEND:")
        for reason in blocked:
            print(f"  - {reason}")
        return
    for lang, label in (("en", "English"), ("hi", "Hindi")):
        print(f"\n--- What parents will get ({label}) " + "-" * 20)
        print(render(order, lang, demo))


def edit(order):
    editable = {k: v for k, v in order.items() if k != "sourceUrl"}
    with tempfile.NamedTemporaryFile("w+", suffix=".json", delete=False) as f:
        json.dump(editable, f, indent=2, ensure_ascii=False)
    try:
        subprocess.run(shlex.split(os.environ.get("EDITOR") or "nano") + [f.name], check=True)
        changed = json.loads(Path(f.name).read_text())
        if not isinstance(changed, dict):
            raise ValueError("expected a JSON object")
    except (subprocess.CalledProcessError, ValueError) as error:
        print(f"Edit discarded: {error}")
        return order
    finally:
        os.unlink(f.name)
    changed["sourceUrl"] = order["sourceUrl"]
    return changed


def main():
    args = [a for a in sys.argv[1:] if a != "--demo"]
    demo = "--demo" in sys.argv
    if len(args) != 1 or not args[0].isdigit():
        sys.exit(__doc__)
    order_id, order = load_sample(args[0])

    match = re.search(r"(?m)^TELEGRAM_BOT_TOKEN=(.+)$", (ROOT.parent / ".env").read_text())
    if not match:
        sys.exit("TELEGRAM_BOT_TOKEN is not set in .env")
    tg = Telegram(match.group(1).strip().strip("\"'"))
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
        show(order, count, blocked, demo)
        choice = input("\nType: send / edit / reject / quit > ").strip().lower()
        if choice == "quit":
            return
        if choice == "edit":
            order, no_note_needed = edit(order), False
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
                print("\nThis order has an exception. Write the note parents will see,")
                print("or type: no note needed")
                en = input("Note in English > ").strip()
                if en.lower() == "no note needed":
                    no_note_needed = True
                else:
                    hi = input("Note in Hindi   > ").strip()
                    note = {"en": en, "hi": hi}
                    if approval.valid_note(note):
                        order["note"] = note
                    else:
                        print("Both languages are needed.")
                    continue  # show the alerts again, with the note, before sending
            confirmed = True
            missing = approval.missing_dates(order)
            if missing:
                confirmed = input(f"{' and '.join(missing)} is not stated in the order. Send anyway? Type yes > ").strip().lower() == "yes"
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
