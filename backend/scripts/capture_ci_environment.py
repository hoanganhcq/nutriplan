"""Capture package/runtime evidence, never environment secrets or approved locks."""

import argparse
import importlib.metadata
import json
import platform
import re
import sys
from pathlib import Path

EXCLUDED_FROM_CANDIDATE = {"meal-analysis-backend", "pip", "setuptools", "wheel"}


def candidate_constraints(packages):
    result = []
    for name, version in sorted(packages.items(), key=lambda item: item[0].lower()):
        normalized = re.sub(r"[-_.]+", "-", name).lower()
        if normalized not in EXCLUDED_FROM_CANDIDATE:
            result.append(f"{name}=={version}")
    return "\n".join(result) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expect-linux-py312", action="store_true")
    args = parser.parse_args()
    if args.expect_linux_py312 and (
        platform.system() != "Linux" or sys.version_info[:2] != (3, 12)
    ):
        raise SystemExit("Evidence must come from Linux and Python 3.12")
    packages = {
        distribution.metadata["Name"]: distribution.version
        for distribution in importlib.metadata.distributions()
    }
    evidence = {
        "python": sys.version,
        "system": platform.system(),
        "machine": platform.machine(),
        "packages": dict(sorted(packages.items())),
        "candidate_only": True,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "environment.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    (args.output_dir / "constraints.candidate.txt").write_text(
        "# CI evidence only. Not approved or used for installation.\n"
        + candidate_constraints(packages),
        encoding="utf-8",
    )
    print(f"Captured {len(packages)} packages on {platform.system()} (candidate only)")


if __name__ == "__main__":
    main()
