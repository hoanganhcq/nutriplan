"""Shared CSV (UTF-8 BOM, Sheets-safe), hashing, bootstrap CI, and run-log helpers."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Iterable

BENCH_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BENCH_ROOT.parent
COMMON_DIR = BENCH_ROOT / "common"
RUN_LOG_PATH = COMMON_DIR / "run_log.csv"
FREEZE_MANIFEST_PATH = COMMON_DIR / "freeze_manifest.json"

FORMULA_PREFIXES = ("=", "+", "-", "@")
RUN_LOG_FIELDS = [
    "run_id",
    "benchmark",
    "benchmark_version",
    "started_at",
    "finished_at",
    "git_commit",
    "model_info",
    "provider",
    "seed",
    "n_rows",
    "status",
    "notes",
]


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def git_commit_short() -> str:
    try:
        return (
            subprocess.check_output(
                [
                    "git",
                    "-c",
                    f"safe.directory={REPO_ROOT.as_posix()}",
                    "rev-parse",
                    "--short",
                    "HEAD",
                ],
                cwd=REPO_ROOT,
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
            or "unknown"
        )
    except Exception:
        return "unknown"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def is_numeric_string(s: str) -> bool:
    if not s:
        return False
    try:
        val = float(s)
        return math.isfinite(val)
    except ValueError:
        return False


def sheets_safe_value(val: Any) -> str:
    """Serialize cell cleanly for Google Sheets without accidental formula triggers."""
    if val is None:
        return ""
    if isinstance(val, bool):
        return "TRUE" if val else "FALSE"
    if isinstance(val, (int, float)):
        if isinstance(val, float) and not math.isfinite(val):
            return ""
        # Keep pure numbers clean (negative numbers like -3.5 are fine ONLY if numeric;
        # however prompt rule says "Không để ô bắt đầu bằng = + - @", so avoid leading '-'
        # on text strings and handle negative signed bias as string only if needed).
        return str(val)
    s = str(val).replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    if s and s[0] in FORMULA_PREFIXES and not is_numeric_string(s):
        s = "'" + s
    return s


def write_csv(path: Path, fieldnames: list[str], rows: Iterable[dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    temp = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8-sig",
            newline="",
            dir=path.parent,
            prefix=f".{path.stem}-",
            suffix=".tmp",
            delete=False,
        ) as fh:
            temp = Path(fh.name)
            writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {k: sheets_safe_value(row.get(k, "")) for k in fieldnames}
                )
                count += 1
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return count


def append_csv(
    path: Path, fieldnames: list[str], rows: Iterable[dict[str, Any]]
) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.is_file() and path.stat().st_size > 0
    count = 0
    with path.open("a", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        if not exists:
            writer.writeheader()
        for row in rows:
            clean = {k: sheets_safe_value(row.get(k, "")) for k in fieldnames}
            writer.writerow(clean)
            count += 1
    return count


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def percentile(values: list[float], p: float) -> float | None:
    """Linearly interpolate at a percentile on the 0–100 scale."""
    if not 0 <= p <= 100:
        raise ValueError("percentile must be between 0 and 100")
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 4)
    idx = (len(ordered) - 1) * p / 100
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return round(ordered[lo], 4)
    return round(ordered[lo] + (ordered[hi] - ordered[lo]) * (idx - lo), 4)


def bootstrap_ci(
    values: list[float],
    *,
    n_resamples: int = 500,
    seed: int = 2026,
    stat: str = "mean",
) -> tuple[float | None, float | None]:
    if len(values) < 10:
        return None, None
    rng = random.Random(seed)
    n = len(values)
    estimates: list[float] = []
    for _ in range(n_resamples):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        if stat == "p95":
            v = percentile(sample, 95)
        else:
            v = sum(sample) / n
        if v is not None:
            estimates.append(v)
    estimates.sort()
    lo = percentile(estimates, 2.5)
    hi = percentile(estimates, 97.5)
    return (
        round(lo, 4) if lo is not None else None,
        round(hi, 4) if hi is not None else None,
    )


def require_unfrozen(key: str) -> None:
    if FREEZE_MANIFEST_PATH.is_file():
        manifest = json.loads(FREEZE_MANIFEST_PATH.read_text(encoding="utf-8"))
        if key in manifest:
            raise ValueError(f"Benchmark {key} is frozen. Use its existing CSVs.")


def require_frozen(key: str) -> str:
    """Check the exact input version before a runner can record measurements."""
    manifest = json.loads(FREEZE_MANIFEST_PATH.read_text(encoding="utf-8"))
    entry = manifest.get(key, {})
    if not entry.get("files"):
        raise ValueError(f"Freeze Benchmark {key} before running it.")
    for name, digest in entry["files"].items():
        path = (BENCH_ROOT / name).resolve()
        if (
            not path.is_relative_to(BENCH_ROOT.resolve())
            or not path.is_file()
            or sha256_file(path) != digest
        ):
            raise ValueError(f"Frozen input changed or is missing: {name}")
    return entry["benchmark_version"]


def record_freeze(key: str, files: list[Path], version: str = "v1") -> dict[str, Any]:
    data: dict[str, Any] = {}
    if FREEZE_MANIFEST_PATH.is_file():
        data = json.loads(FREEZE_MANIFEST_PATH.read_text(encoding="utf-8"))
    file_hashes = {}
    for p in sorted(files):
        rel = p.resolve().relative_to(BENCH_ROOT.resolve()).as_posix()
        file_hashes[rel] = sha256_file(p)
    if old := data.get(key):
        if old.get("benchmark_version") == version and old.get("files") == file_hashes:
            return old
        raise ValueError(
            f"Benchmark {key} is frozen. Archive it before creating a new version."
        )
    entry = {
        "benchmark_version": version,
        "frozen_at": utc_now_iso(),
        "file_count": len(file_hashes),
        "files": file_hashes,
    }
    data[key] = entry
    FREEZE_MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    FREEZE_MANIFEST_PATH.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return entry


def log_run(
    *,
    run_id: str,
    benchmark: str,
    benchmark_version: str,
    started_at: str,
    finished_at: str,
    model_info: str,
    provider: str,
    seed: int | str,
    n_rows: int,
    status: str,
    notes: str = "",
) -> None:
    append_csv(
        RUN_LOG_PATH,
        RUN_LOG_FIELDS,
        [
            {
                "run_id": run_id,
                "benchmark": benchmark,
                "benchmark_version": benchmark_version,
                "started_at": started_at,
                "finished_at": finished_at,
                "git_commit": git_commit_short(),
                "model_info": model_info,
                "provider": provider,
                "seed": seed,
                "n_rows": n_rows,
                "status": status,
                "notes": notes,
            }
        ],
    )
