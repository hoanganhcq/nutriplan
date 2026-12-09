"""Run NutriPlan's llama.cpp server with a key from the backend configuration."""

import argparse
import os
import subprocess
from pathlib import Path

from app.core.config import settings
from app.services.medical_llm import LOCAL_HOST, LOCAL_MODEL, LOCAL_PORT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--server", type=Path, required=True, help="Path to llama-server.exe"
    )
    parser.add_argument(
        "--model", type=Path, required=True, help="Path to a local GGUF model"
    )
    parser.add_argument(
        "--device", help="Optional llama.cpp device name from --list-devices"
    )
    args = parser.parse_args()

    key = settings.local_medical_llm_api_key
    if not key or not key.get_secret_value().strip():
        parser.error("Set LOCAL_MEDICAL_LLM_API_KEY in backend/.env")
    if not args.server.is_file() or not args.model.is_file():
        parser.error("The llama.cpp executable and GGUF model must be local files")

    command = [
        str(args.server.resolve()),
        "--model",
        str(args.model.resolve()),
        "--alias",
        LOCAL_MODEL,
        "--host",
        LOCAL_HOST,
        "--port",
        str(LOCAL_PORT),
        "--ctx-size",
        "4096",
        "--parallel",
        "1",
        "--no-webui",
        "--no-cache-prompt",
        "--log-disable",
    ]
    if args.device:
        command.extend(("--device", args.device))
    exit_code = subprocess.call(
        command, env=os.environ | {"LLAMA_API_KEY": key.get_secret_value().strip()}
    )
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
