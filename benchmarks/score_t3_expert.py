"""Score T3 expert agreement once a real dietitian/clinician fills out t3_expert_review_template.csv."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

DEFAULT_CSV = Path(__file__).resolve().parent / "t3_expert_review_template.csv"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", nargs="?", type=Path, default=DEFAULT_CSV)
    args = parser.parse_args()
    if not args.csv_path.is_file():
        raise SystemExit(f"Missing CSV: {args.csv_path}")

    total = 0
    reviewed = 0
    agreed = 0
    reviewers = set()
    with args.csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            total += 1
            val = (row.get("expert_agrees_1_or_0") or "").strip()
            if val in {"0", "1"}:
                reviewed += 1
                agreed += int(val)
                if rev := (row.get("reviewer_id") or "").strip():
                    reviewers.add(rev)

    if reviewed == 0:
        print(
            json.dumps(
                {
                    "status": "not_measurable_awaiting_clinician",
                    "total_scenarios": total,
                    "reviewed": 0,
                    "agreement_pct": None,
                    "meets_min_85": False,
                    "meets_good_90": False,
                    "note": "Chưa có chuyên gia dinh dưỡng thật điền cột expert_agrees_1_or_0.",
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return

    pct = round(agreed / reviewed * 100, 2)
    print(
        json.dumps(
            {
                "status": "measured_by_expert",
                "total_scenarios": total,
                "reviewed": reviewed,
                "agreed": agreed,
                "agreement_pct": pct,
                "meets_min_85": pct >= 85.0,
                "meets_good_90": pct >= 90.0,
                "reviewers": sorted(reviewers),
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()

