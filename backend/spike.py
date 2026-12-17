"""Run the sample orders through Bedrock and score them against samples/labels.json.

Usage (from backend/):  .venv/bin/python spike.py <bedrock-model-id> [filename-substring]
Region and profile come from AWS_REGION / AWS_PROFILE.
"""

import json
import os
import sys
import time
from pathlib import Path

import boto3
from botocore.config import Config

sys.path.insert(0, str(Path(__file__).parent / "src"))
from chhutti.extraction import extract, status_for  # noqa: E402

SAMPLES = Path(__file__).parent.parent / "samples"


def classes_of(order):
    return sorted(" ".join(r.get("classes", "").lower().split()) for r in order.get("rules") or [])


def rules_of(order):
    return sorted(
        (" ".join(r.get("classes", "").lower().split()), r.get("action"), r.get("start") or "", r.get("end") or "")
        for r in order.get("rules") or []
    )


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    model_id = sys.argv[1]
    only = sys.argv[2] if len(sys.argv) > 2 else ""
    client = boto3.client(
        "bedrock-runtime",
        region_name=os.environ.get("AWS_REGION", "ap-south-1"),
        config=Config(read_timeout=120, retries={"max_attempts": 6, "mode": "adaptive"}),
    )
    labels = json.loads((SAMPLES / "labels.json").read_text())
    passed = orders = 0
    for name, want in labels.items():
        if only not in name:
            continue
        t0 = time.monotonic()
        try:
            got = extract((SAMPLES / name).read_bytes(), client, model_id)
        except Exception as e:
            print(f"ERROR {name}: {type(e).__name__}: {e}")
            orders += bool(want["isSchoolOrder"])
            continue
        took = f"{time.monotonic() - t0:.1f}s"
        if not want["isSchoolOrder"]:
            ok = got.get("isSchoolOrder") is False
            print(f"{'PASS ' if ok else 'FAIL '} {name}  ({took})  negative control")
            continue
        orders += 1
        checks = {
            "district": (want["district"], got.get("district")),
            "effectiveFrom": (want["effectiveFrom"], got.get("effectiveFrom")),
            "effectiveTo": (want["effectiveTo"], got.get("effectiveTo")),
            "classes": (classes_of(want), classes_of(got)),
        }
        wrong = {k: v for k, v in checks.items() if v[0] != v[1]}
        passed += not wrong
        print(f"{'FAIL ' if wrong else 'PASS '} {name}  ({took})  -> {status_for(got)}")
        for k, (w, g) in wrong.items():
            print(f"        {k}: expected {w!r}, got {g!r}")
        if rules_of(want) != rules_of(got):
            print(f"        rules (not gated): expected {rules_of(want)}\n                           got      {rules_of(got)}")
    print(f"\n{passed}/{orders} school orders correct on district, dates and classes (gate: 8/10)")


if __name__ == "__main__":
    main()
