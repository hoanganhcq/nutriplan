"""Verify 100% completeness between common/metrics_catalog.csv and summary/summary_metrics.csv."""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.csv_utils import BENCH_ROOT, COMMON_DIR, read_csv


def check_completeness() -> list[str]:
    errors: list[str] = []
    catalog = read_csv(COMMON_DIR / "metrics_catalog.csv")
    summary = read_csv(BENCH_ROOT / "summary/summary_metrics.csv")
    if not catalog:
        return ["metrics_catalog.csv is empty or missing"]
    if not summary:
        return ["summary_metrics.csv is empty or missing"]

    cat_ids = {r["metric_id"] for r in catalog}
    expected = {
        f"{suite}-{i:02d}"
        for suite, n in (("A", 20), ("B", 23), ("C", 20), ("D", 19))
        for i in range(1, n + 1)
    }
    if cat_ids != expected or len(catalog) != len(expected):
        errors.append(
            "The catalog must contain each of the 82 specified metric IDs exactly once"
        )
    sum_by_id: dict[str, list[dict[str, str]]] = {}
    for r in summary:
        sum_by_id.setdefault(r["metric_id"], []).append(r)

    missing = sorted(cat_ids - set(sum_by_id.keys()))
    extra = sorted(set(sum_by_id.keys()) - cat_ids)
    if missing:
        errors.append(
            f"Metrics in catalog but NOT computed in summary_metrics.csv: {missing}"
        )
    if extra:
        errors.append(
            f"Metrics in summary_metrics.csv but NOT in metrics_catalog.csv: {extra}"
        )

    for mid in sorted(cat_ids & set(sum_by_id.keys())):
        rows = sum_by_id[mid]
        if sum(r.get("is_headline") == "TRUE" for r in rows) != 1:
            errors.append(
                f"{mid}: expected exactly one headline row in summary_metrics.csv"
            )
        for r in rows:
            st = r.get("status", "")
            if st not in ("ok", "blocked", "insufficient_data"):
                errors.append(f"{mid} (slice={r.get('slice')}): invalid status {st!r}")
            n = r.get("n_samples", "")
            if not n.isdigit():
                errors.append(
                    f"{mid} (slice={r.get('slice')}): n_samples must be a nonnegative integer"
                )
            try:
                numeric = math.isfinite(float(r.get("value", "")))
            except ValueError:
                numeric = False
            if st == "ok" and (not numeric or not n.isdigit() or int(n) < 1):
                errors.append(
                    f"{mid} (slice={r.get('slice')}): status=ok requires a finite value and positive n"
                )
            if (
                st in ("blocked", "insufficient_data")
                and not r.get("notes", "").strip()
            ):
                errors.append(
                    f"{mid} (slice={r.get('slice')}): status={st} requires reason in notes"
                )

    return errors


def main() -> int:
    errs = check_completeness()
    if errs:
        print(f"METRIC COMPLETENESS FAILED ({len(errs)} issues):")
        for e in errs[:50]:
            print("  -", e)
        return 1
    cat_count = len(read_csv(COMMON_DIR / "metrics_catalog.csv"))
    sum_count = len(read_csv(BENCH_ROOT / "summary/summary_metrics.csv"))
    print(
        f"METRIC COMPLETENESS PASSED: {cat_count}/{cat_count} catalog metrics present ({sum_count} total rows incl. slices)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
