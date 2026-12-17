#!/usr/bin/env python3
"""Download the sample orders from their official sources into this folder.

Usage: python3 samples/fetch.py [destination-folder]
"""

import hashlib
import sys
import urllib.request
from pathlib import Path

FILES = {
    "01-lucknow-timing.pdf": (
        "https://cdn.s3waas.gov.in/s3310dcbbf4cce62f762a2aaa148d556bd/uploads/2023/01/2023010178.pdf",
        "6e7089cfbea6b489314e7b22bc056597ab040b54f182475217f76264f6537690",
    ),
    "02-budaun-timing-no-start-date.pdf": (
        "https://cdn.s3waas.gov.in/s36c9882bbac1c7093bd25041881277658/uploads/2024/01/2024012354.pdf",
        "4b308b00f03a662b8d3cfb676523b95aa5dc14fcdd42b4b1e1f28d34dec8c8b8",
    ),
    "03-budaun-timing-extension.pdf": (
        "https://cdn.s3waas.gov.in/s36c9882bbac1c7093bd25041881277658/uploads/2024/01/2024012885.pdf",
        "800f98e4f37b7e15a3e6b70f5162628869fa922198856cebc9bfc6995533b1a2",
    ),
    "04-budaun-timing-second-extension.pdf": (
        "https://cdn.s3waas.gov.in/s36c9882bbac1c7093bd25041881277658/uploads/2024/02/2024020144.pdf",
        "a2260546f410b57f6e3c66ebad76575221b7f018b2aa90e8793f5da07419e452",
    ),
    "05-kanpur-closed-9-12.pdf": (
        "https://cdn.s3waas.gov.in/s31700002963a49da13542e0726b7bb758/uploads/2023/01/2023010899.pdf",
        "afd96e6b578587a6f3974fdcc453c1931d41bf3783e9d227c6db2e9fabe25f16",
    ),
    "06-kanpur-closed-and-online.pdf": (
        "https://cdn.s3waas.gov.in/s31700002963a49da13542e0726b7bb758/uploads/2025/01/2025010782.pdf",
        "fbbbdda1ff6dd2b76a5fbabc564edef94dde5f8f1f9a3a2d596c3accbbe45396",
    ),
    "07-kanpur-closed-and-online-one-day.pdf": (
        "https://cdn.s3waas.gov.in/s31700002963a49da13542e0726b7bb758/uploads/2025/01/2025011321.pdf",
        "dd1def2f181319d87c3f41f2785b74f7cc25424003785ede468af333c544e2c1",
    ),
    "08-kanpur-rain-holiday.pdf": (
        "https://cdn.s3waas.gov.in/s31700002963a49da13542e0726b7bb758/uploads/2024/09/2024091399.pdf",
        "ce32272510fe1d742d18f627c852b1175ee10adb039af1863aa504e90050280c",
    ),
    "09-kanpur-timing-restored.pdf": (
        "https://cdn.s3waas.gov.in/s31700002963a49da13542e0726b7bb758/uploads/2023/02/2023020660.pdf",
        "4225cc6b4d42983745d4bbe2fc182105834fe3e3430c8f31dec3db85cce302ab",
    ),
    "10-kanpur-summer-timing.pdf": (
        "https://cdn.s3waas.gov.in/s31700002963a49da13542e0726b7bb758/uploads/2023/04/2023041892.pdf",
        "3a66fd1568ca5917df233d885e04f4f567e1092d5ddb487556235e9cceec5323",
    ),
    "11-gorakhpur-not-a-school-order.pdf": (
        "https://cdn.s3waas.gov.in/s301386bd6d8e091c2ab4c7c7de644d37b/uploads/2026/12/17975152726046.pdf",
        "40417c2a02c2192bad7106c7974cc5d11105f483047442ef1e937631fea65aa1",
    ),
}


def main():
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    failed = 0
    for name, (url, expected) in FILES.items():
        path = dest / name
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == expected:
            print(f"have  {name}")
            continue
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(request, timeout=30).read()
        except OSError as error:
            print(f"FAIL  {name}: {error}")
            failed += 1
            continue
        if hashlib.sha256(data).hexdigest() != expected:
            print(f"FAIL  {name}: download does not match the recorded checksum")
            failed += 1
            continue
        path.write_bytes(data)
        print(f"ok    {name}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
