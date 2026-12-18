"""Build the site and publish it to Amplify.  Usage (from backend/): .venv/bin/python publish_web.py"""

import io
import os
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import boto3

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT.parent / "frontend"
sys.path.insert(0, str(ROOT / "src"))
from chhutti.console import read_env  # noqa: E402


def main():
    env = read_env(ROOT.parent / ".env")
    session = boto3.Session(profile_name=env.get("AWS_PROFILE"), region_name=env.get("AWS_REGION", "ap-south-1"))
    stack = session.client("cloudformation").describe_stacks(StackName="chhutti")["Stacks"][0]
    out = {o["OutputKey"]: o["OutputValue"] for o in stack["Outputs"]}

    subprocess.run(["npm", "run", "build"], cwd=FRONTEND, check=True, env=os.environ | {"VITE_API_URL": out["ApiUrl"]})
    archive = io.BytesIO()
    dist = FRONTEND / "dist"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for path in dist.rglob("*"):
            if path.is_file():
                z.write(path, path.relative_to(dist))

    amplify = session.client("amplify")
    app = {"appId": out["WebAppId"], "branchName": "main"}
    deployment = amplify.create_deployment(**app)
    request = urllib.request.Request(deployment["zipUploadUrl"], data=archive.getvalue(), method="PUT",
                                     headers={"content-type": "application/zip"})
    urllib.request.urlopen(request, timeout=60).close()
    amplify.start_deployment(**app, jobId=deployment["jobId"])
    for _ in range(40):
        status = amplify.get_job(**app, jobId=deployment["jobId"])["job"]["summary"]["status"]
        if status in ("SUCCEED", "FAILED", "CANCELLED"):
            break
        time.sleep(3)
    if status != "SUCCEED":
        sys.exit(f"deployment {status}")
    print(out["WebUrl"])


if __name__ == "__main__":
    main()
