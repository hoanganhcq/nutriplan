"""Run the installed llama.cpp server on the local NutriPlan endpoint."""

import argparse
import os
import subprocess
from pathlib import Path

from app.core.config import settings
from app.services.local_explanation import HOST, MODEL, PORT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    args = parser.parse_args()
    if not args.server.is_file() or not args.model.is_file():
        parser.error("Provide local paths to llama-server and the GGUF model.")
    key = settings.local_medical_llm_api_key
    env = dict(os.environ)
    if key:
        env["LLAMA_API_KEY"] = key.get_secret_value()
    command = [
        str(args.server.resolve()), "--model", str(args.model.resolve()),
        "--alias", MODEL, "--host", HOST, "--port", str(PORT),
        "--ctx-size", "2048", "--parallel", "1", "--no-webui",
        "--no-cache-prompt", "--log-disable",
    ]
    return subprocess.call(command, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
