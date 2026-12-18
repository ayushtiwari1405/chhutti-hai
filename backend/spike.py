"""Run the sample orders through a model and score them against samples/labels.json.

Usage (from backend/):  .venv/bin/python spike.py <model-id> [filename-substring]
gemini-... and claude-... IDs use GEMINI_API_KEY / ANTHROPIC_API_KEY from .env; Bedrock IDs use AWS_REGION / AWS_PROFILE.
"""

import json
import os
import sys
import time
from pathlib import Path

import anthropic
import boto3
from botocore.config import Config

sys.path.insert(0, str(Path(__file__).parent / "src"))
from chhutti.console import read_env  # noqa: E402
from chhutti.extraction import class_range, extract, status_for  # noqa: E402
from chhutti.gemini import Gemini  # noqa: E402

SAMPLES = Path(__file__).parent.parent / "samples"


def classes_of(order):
    return {class_range(r.get("classes") or "") for r in order.get("rules") or []}


def rules_of(order):
    return sorted(
        (str(class_range(r.get("classes") or "")), r.get("action"), r.get("start") or "", r.get("end") or "")
        for r in order.get("rules") or []
    )


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    model_id = sys.argv[1]
    only = sys.argv[2] if len(sys.argv) > 2 else ""
    if model_id.startswith("gemini-"):
        key = read_env(SAMPLES.parent / ".env").get("GEMINI_API_KEY")
        if not key:
            sys.exit("GEMINI_API_KEY is not set in .env")
        client = Gemini(key, timeout=120)
    elif model_id.startswith("claude-"):
        key = read_env(SAMPLES.parent / ".env").get("ANTHROPIC_API_KEY")
        if not key:
            sys.exit("ANTHROPIC_API_KEY is not set in .env")
        client = anthropic.Anthropic(api_key=key, timeout=120)
    else:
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
