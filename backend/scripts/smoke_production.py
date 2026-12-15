"""Start a real local production API against an intentionally absent local DB."""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def main():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = os.environ | {
        "ENVIRONMENT": "production",
        "DATABASE_URL": "mysql://smoke:smoke@127.0.0.1:1/nutriplan",
        "CORS_ORIGINS": '["https://app.example.invalid"]',
        "VISION_PROVIDER": "unavailable",
        "DATABASE_CONNECT_TIMEOUT_SECONDS": "1",
    }
    started = time.monotonic()
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
    )

    def probe(path, method="GET", headers=None):
        try:
            response = urlopen(
                Request(
                    f"http://127.0.0.1:{port}{path}",
                    method=method,
                    headers=headers or {},
                ),
                timeout=5,
            )
        except HTTPError as error:
            response = error
        with response:
            return response.status, dict(response.headers), response.read()

    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("API exited before liveness")
            try:
                if probe("/health/live")[0] == 200:
                    break
            except (URLError, OSError):
                pass
            time.sleep(0.1)
        else:
            raise RuntimeError("API startup timeout")
        print(f"Startup PASS in {time.monotonic() - started:.2f}s", flush=True)
        checks = [
            ("/health/live", 200),
            ("/health/ready", 503),
            ("/docs", 404),
            ("/services/vision", 200),
        ]
        for path, expected in checks:
            status, _, body = probe(path)
            assert status == expected, (path, status)
            if path == "/services/vision":
                assert json.loads(body)["status"] == "unavailable"
            print(f"{path}: {status}", flush=True)
        assert probe("/dev/seed-demo", "POST")[0] == 404
        allowed = probe(
            "/health/live", headers={"Origin": "https://app.example.invalid"}
        )
        assert (
            allowed[1].get("access-control-allow-origin")
            == "https://app.example.invalid"
        )
        denied = probe(
            "/health/live", headers={"Origin": "https://untrusted.example.invalid"}
        )
        assert "access-control-allow-origin" not in denied[1]
        print("Production route guards and exact-origin CORS: PASS", flush=True)
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


if __name__ == "__main__":
    main()
