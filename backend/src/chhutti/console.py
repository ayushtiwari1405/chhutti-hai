"""Terminal helpers shared by review.py (local) and admin.py (AWS)."""

import json
import os
import shlex
import subprocess
import tempfile
from pathlib import Path


def read_env(path) -> dict:
    values = {}
    if Path(path).exists():
        for line in Path(path).read_text().splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.lstrip().startswith("#"):
                values[key.strip()] = value.strip().strip("\"'")
    return values


def show(order, *, subscribers, blocked, alerts, source_url):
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
    print(f"Source:      {source_url}")
    if blocked:
        print("\nCANNOT SEND:")
        for reason in blocked:
            print(f"  - {reason}")
        return
    for lang, label in (("en", "English"), ("hi", "Hindi")):
        print(f"\n--- What parents will get ({label}) " + "-" * 20)
        print(alerts[lang])


def edit(order: dict) -> dict:
    """Open the fields in $EDITOR. Returns the old order if the result isn't usable."""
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
    if "sourceUrl" in order:
        changed["sourceUrl"] = order["sourceUrl"]
    return changed


def ask_note():
    """Returns a note, "none" if the operator says none is needed, or None if incomplete."""
    print("\nThis order has an exception. Write the note parents will see,")
    print("or type: no note needed")
    en = input("Note in English > ").strip()
    if en.lower() == "no note needed":
        return "none"
    hi = input("Note in Hindi   > ").strip()
    if en and hi:
        return {"en": en, "hi": hi}
    print("Both languages are needed.")
    return None


def confirm_missing(missing: list) -> bool:
    if not missing:
        return True
    return input(f"{' and '.join(missing)} is not stated in the order. Send anyway? Type yes > ").strip().lower() == "yes"
