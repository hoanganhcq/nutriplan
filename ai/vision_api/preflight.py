"""Offline local preflight: imports and verifies assets, never loads/retrains weights."""

import hashlib
import importlib
import json
import os
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[2]
    model = root / "ai/models/vietfood"
    try:
        manifest = json.loads((model / "manifest.json").read_text(encoding="utf-8"))
        for entry in manifest["files"]:
            path = (model / entry["path"]).resolve()
            if not path.is_relative_to(model.resolve()) or not path.is_file():
                raise ValueError("missing model asset")
            if (
                path.stat().st_size != entry["bytes"]
                or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]
            ):
                raise ValueError("model asset hash mismatch")
    except (OSError, ValueError, KeyError):
        print(
            "PREFLIGHT FAILED: model package missing or integrity check failed; restore original assets."
        )
        return 1
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    config = root / ".dev-logs/ultralytics"
    config.mkdir(parents=True, exist_ok=True)
    os.environ["YOLO_CONFIG_DIR"] = str(config)
    for name in (
        "fastapi",
        "uvicorn",
        "torch",
        "torchvision",
        "ultralytics",
        "PIL",
        "jsonschema",
    ):
        try:
            importlib.import_module(name)
        except Exception:  # noqa: BLE001 -- library import failures need safe diagnostics
            print(
                f"PREFLIGHT FAILED: cannot import {name}; use backend/.venv and the Vision requirements."
            )
            return 1
    print(
        "PREFLIGHT OK: Python dependencies and original checkpoint hashes verified (no inference/download)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
