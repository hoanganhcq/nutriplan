"""Probe a real CI image over loopback, with MySQL both available and stopped."""

import argparse
import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def verify_responses(probe, database_ready):
    expected_ready = 200 if database_ready else 503
    checks = {
        "/health/live": 200,
        "/health/ready": expected_ready,
        "/health": expected_ready,
        "/docs": 404,
        "/redoc": 404,
        "/services/vision": 200,
    }
    for path, expected in checks.items():
        status, _, body = probe(path)
        if status != expected:
            raise RuntimeError(f"{path}: expected {expected}, got {status}")
        if path == "/health":
            expected_db = "ok" if database_ready else "down"
            if json.loads(body)["services"]["db"] != expected_db:
                raise RuntimeError("Health database status disagrees with readiness")
        if path == "/services/vision":
            vision = json.loads(body)
            if vision["status"] != "unavailable" or vision["provider"] != "unavailable":
                raise RuntimeError("CI must keep AI inference disabled")
        print(f"{path}: {status}")
    if probe("/dev/seed-demo", method="POST")[0] != 404:
        raise RuntimeError("Production image exposes a development route")
    allowed = "https://app.example.invalid"
    headers = probe("/health/live", headers={"Origin": allowed})[1]
    if headers.get("access-control-allow-origin") != allowed:
        raise RuntimeError("Allowed CORS origin missing")
    if (
        "access-control-allow-origin"
        in probe(
            "/health/live", headers={"Origin": "https://untrusted.example.invalid"}
        )[1]
    ):
        raise RuntimeError("Untrusted CORS origin was allowed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8010")
    parser.add_argument("--database", choices=["up", "down"], required=True)
    args = parser.parse_args()
    parsed = urlsplit(args.base_url)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1":
        raise SystemExit("The CI smoke target must be a local loopback container")

    def probe(path, method="GET", headers=None):
        request = Request(args.base_url + path, method=method, headers=headers or {})
        try:
            response = urlopen(request, timeout=3)
        except HTTPError as error:
            response = error
        with response:
            return response.status, dict(response.headers), response.read()

    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        try:
            if probe("/health/live")[0] == 200:
                break
        except (URLError, OSError):
            pass
        time.sleep(0.5)
    else:
        raise SystemExit("Container did not become live within 45s")
    verify_responses(probe, database_ready=args.database == "up")


if __name__ == "__main__":
    main()
