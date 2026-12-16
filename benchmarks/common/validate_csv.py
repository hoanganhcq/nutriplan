"""Validate all NutriPlan benchmark CSV files (UTF-8 BOM, schema, formula safety, freeze hash, A constraints)."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.csv_utils import (
    BENCH_ROOT,
    COMMON_DIR,
    FORMULA_PREFIXES,
    FREEZE_MANIFEST_PATH,
    REPO_ROOT,
    is_numeric_string,
    read_csv,
    sha256_file,
)

REQUIRED_COLUMNS: dict[str, list[str]] = {
    "common/thresholds.csv": [
        "metric_id",
        "benchmark",
        "metric_name",
        "gate_type",
        "operator",
        "threshold",
        "threshold_source",
    ],
    "common/metrics_catalog.csv": [
        "metric_id",
        "benchmark",
        "metric_name",
        "definition_formula",
        "unit",
        "direction",
        "gate_type",
        "data_source_file",
        "computed_by_function",
        "status_in_this_run",
    ],
    "common/run_log.csv": [
        "run_id",
        "benchmark",
        "benchmark_version",
        "started_at",
        "git_commit",
        "status",
    ],
    "A_vision/A_golden.csv": [
        "row_id",
        "benchmark_version",
        "image_file",
        "num_dishes",
        "d1_food_id",
        "d1_class_name",
        "d1_bbox_xyxy_norm",
        "d2_food_id",
        "d2_class_name",
        "d2_bbox_xyxy_norm",
        "image_sha256",
        "leakage_check",
    ],
    "A_vision/A_instances_gt.csv": [
        "row_id",
        "instance_idx",
        "benchmark_version",
        "image_file",
        "food_id",
        "class_name",
        "bbox_xyxy_norm",
        "portion_gt_source",
    ],
    "A_vision/A_image_manifest.csv": [
        "image_file",
        "source_url",
        "license",
        "sha256",
        "phash",
        "status",
    ],
    "B_rag/B_golden.csv": [
        "row_id",
        "benchmark_version",
        "slice",
        "conditions",
        "allergens",
        "expected_core_chunk_ids",
        "expected_payload_json",
    ],
    "C_menu/C_scenarios.csv": [
        "row_id",
        "benchmark_version",
        "scenario_type",
        "conditions",
        "allergens",
        "target_kcal",
        "expected_feasible",
    ],
    "D_e2e/D_scenarios.csv": [
        "row_id",
        "flow_id",
        "scenario_name",
        "expected_final_outcome",
        "expected_steps_json",
    ],
    "summary/summary_metrics.csv": [
        "metric_id",
        "benchmark",
        "value",
        "n_samples",
        "slice",
        "run_id",
        "computed_at",
        "status",
    ],
    "summary/release_gate.csv": [
        "benchmark",
        "metric_id",
        "metric_name",
        "value",
        "operator",
        "threshold",
        "passed",
        "gate_type",
        "threshold_source",
        "n_samples",
        "status",
    ],
    "summary/metrics_report.csv": [
        "metric_id",
        "value",
        "n_samples",
        "operator",
        "threshold",
        "verdict",
        "status",
        "run_id",
    ],
}


def load_supported_classes() -> set[str]:
    mm = json.loads(
        (REPO_ROOT / "data/knowledge_base/vietfood/data/model_mapping.json").read_text(
            encoding="utf-8"
        )
    )
    config = json.loads(
        (REPO_ROOT / "ai/models/vietfood/config.json").read_text(encoding="utf-8")
    )
    ids = set(config["recognition"]["supported_class_ids"])
    return {
        e["model_label"]
        for e in mm["entries"]
        if e.get("supported_output") and e["dataset_class_id"] in ids
    }


def validate_bbox_norm(bbox_str: str) -> bool:
    parts = [p.strip() for p in bbox_str.split(",")]
    if len(parts) != 4:
        return False
    try:
        x1, y1, x2, y2 = [float(p) for p in parts]
    except ValueError:
        return False
    return 0.0 <= x1 < x2 <= 1.0 and 0.0 <= y1 < y2 <= 1.0


def validate_all(*, check_freeze: bool = True) -> list[str]:
    errors: list[str] = []
    supported_classes = load_supported_classes()
    for required in REQUIRED_COLUMNS:
        if not (BENCH_ROOT / required).is_file():
            errors.append(f"Missing required CSV: {required}")

    # Check every CSV under the structured benchmark directories
    scan_dirs = [
        COMMON_DIR,
        BENCH_ROOT / "A_vision",
        BENCH_ROOT / "B_rag",
        BENCH_ROOT / "C_menu",
        BENCH_ROOT / "D_e2e",
        BENCH_ROOT / "summary",
    ]
    csv_files: list[Path] = []
    for d in scan_dirs:
        if d.is_dir():
            csv_files.extend(sorted(d.glob("*.csv")))

    for path in csv_files:
        rel = path.relative_to(BENCH_ROOT).as_posix()
        raw = path.read_bytes()
        if not raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"{rel}: missing UTF-8 BOM")
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            fields = reader.fieldnames or []
            if rel in REQUIRED_COLUMNS:
                missing = [c for c in REQUIRED_COLUMNS[rel] if c not in fields]
                if missing:
                    errors.append(f"{rel}: missing columns {missing}")
            seen_ids: set[str] = set()
            is_golden = rel.endswith(("_golden.csv", "_scenarios.csv"))
            for lineno, row in enumerate(reader, start=2):
                if None in row or any(val is None for val in row.values()):
                    errors.append(f"{rel}:{lineno}: row does not match header")
                    continue
                for col, val in row.items():
                    if (
                        val
                        and val[0] in FORMULA_PREFIXES
                        and not is_numeric_string(val)
                    ):
                        errors.append(
                            f"{rel}:{lineno}:{col}: starts with formula char {val[:12]!r}"
                        )
                if is_golden and "row_id" in row:
                    rid = row["row_id"]
                    if not rid:
                        errors.append(f"{rel}:{lineno}: empty row_id")
                    elif rid in seen_ids:
                        errors.append(f"{rel}:{lineno}: duplicate row_id {rid}")
                    seen_ids.add(rid)

                # Special Benchmark A constraints
                if rel == "A_vision/A_golden.csv":
                    if row.get("num_dishes") != "2":
                        errors.append(
                            f"{rel}:{lineno}: num_dishes != 2 ({row.get('num_dishes')})"
                        )
                    for prefix in ("d1_", "d2_"):
                        cls_name = row.get(prefix + "class_name", "")
                        if cls_name not in supported_classes:
                            errors.append(
                                f"{rel}:{lineno}: {prefix}class_name {cls_name!r} not in 57 supported classes"
                            )
                        if not validate_bbox_norm(
                            row.get(prefix + "bbox_xyxy_norm", "")
                        ):
                            errors.append(
                                f"{rel}:{lineno}: invalid {prefix}bbox_xyxy_norm"
                            )
                        if row.get(prefix + "bbox_source") not in (
                            "agent_manual",
                            "independent_detector_verified",
                        ):
                            errors.append(
                                f"{rel}:{lineno}: missing manual or independent bbox provenance"
                            )
                    img_rel = row.get("image_file", "")
                    image_dir = (BENCH_ROOT / "A_vision" / "images").resolve()
                    img_path = (BENCH_ROOT / "A_vision" / img_rel).resolve()
                    if not img_path.is_relative_to(image_dir) or not img_path.is_file():
                        errors.append(f"{rel}:{lineno}: missing image file {img_rel}")
                    else:
                        actual_hash = sha256_file(img_path)
                        if (
                            row.get("image_sha256")
                            and actual_hash != row["image_sha256"]
                        ):
                            errors.append(
                                f"{rel}:{lineno}: image SHA-256 mismatch for {img_rel}"
                            )

    a_dir = BENCH_ROOT / "A_vision"
    golden = {r["row_id"]: r for r in read_csv(a_dir / "A_golden.csv")}
    manifest = [
        r for r in read_csv(a_dir / "A_image_manifest.csv") if r["status"] == "accepted"
    ]
    indices: dict[str, list[str]] = {rid: [] for rid in golden}
    for instance in read_csv(a_dir / "A_instances_gt.csv"):
        rid = instance["row_id"]
        if rid not in golden:
            errors.append(f"A_instances_gt.csv: unknown row_id {rid}")
            continue
        indices[rid].append(instance["instance_idx"])
    for rid, slots in indices.items():
        if sorted(slots) != ["1", "2"]:
            errors.append(
                f"A_instances_gt.csv: expected one row each for dishes 1 and 2 of {rid}"
            )
    if len(manifest) != len(golden) or {r["row_id"] for r in manifest} != set(golden):
        errors.append(
            "A_image_manifest.csv: accepted images do not match the golden cohort"
        )
    for row in manifest:
        expected = golden.get(row["row_id"], {})
        if (
            row["sha256"] != expected.get("image_sha256")
            or row["image_file"] != expected.get("image_file")
            or not all(
                row.get(column)
                for column in ("author", "license_url", "page_url", "phash")
            )
        ):
            errors.append(
                f"A_image_manifest.csv: invalid provenance for {row['row_id']}"
            )

    if check_freeze and not FREEZE_MANIFEST_PATH.is_file():
        errors.append("Missing freeze_manifest.json")
    if check_freeze and FREEZE_MANIFEST_PATH.is_file():
        freeze = json.loads(FREEZE_MANIFEST_PATH.read_text(encoding="utf-8"))
        for key, entry in freeze.items():
            for rel, expected_hash in entry.get("files", {}).items():
                fp = (BENCH_ROOT / rel).resolve()
                if not fp.is_relative_to(BENCH_ROOT.resolve()) or not fp.is_file():
                    errors.append(f"freeze[{key}]: missing frozen file {rel}")
                elif sha256_file(fp) != expected_hash:
                    errors.append(
                        f"freeze[{key}]: SHA-256 changed after freeze for {rel}"
                    )

    return errors


def main() -> int:
    errs = validate_all(check_freeze="--no-freeze" not in sys.argv)
    if errs:
        print(f"VALIDATION FAILED ({len(errs)} errors):")
        for e in errs[:40]:
            print("  -", e)
        return 1
    print(
        "VALIDATION PASSED: all CSVs valid UTF-8 BOM, schema-compliant, formula-safe, and freeze hashes intact."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
