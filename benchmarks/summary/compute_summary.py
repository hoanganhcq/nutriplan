"""Compute all 82 NutriPlan benchmark metrics (A-01..20, B-01..23, C-01..20, D-01..19),
slice breakdowns, bootstrap 95% CIs, and strict Release Gate verdicts.

Outputs:
  - benchmarks/summary/summary_metrics.csv
  - benchmarks/summary/release_gate.csv
  - Updates `status_in_this_run` in benchmarks/common/metrics_catalog.csv
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import sys
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BENCH_ROOT.parent
sys.path.insert(0, str(BENCH_ROOT))

from common.csv_utils import (
    COMMON_DIR,
    bootstrap_ci,
    percentile,
    read_csv,
    utc_now_iso,
    write_csv,
)

SUMMARY_DIR = BENCH_ROOT / "summary"
SUMMARY_DIR.mkdir(parents=True, exist_ok=True)

SUMMARY_FIELDS = [
    "metric_id",
    "benchmark",
    "metric_name",
    "value",
    "unit",
    "ci_low",
    "ci_high",
    "n_samples",
    "slice",
    "is_headline",
    "run_id",
    "computed_at",
    "status",
    "notes",
]
FLOW_IDS = ("F1", "F2", "F3")

GATE_FIELDS = [
    "benchmark",
    "metric_id",
    "metric_name",
    "value",
    "unit",
    "operator",
    "threshold",
    "threshold_good",
    "passed",
    "verdict",
    "gate_type",
    "threshold_source",
    "n_samples",
    "run_id",
    "status",
    "notes",
]


def f_float(v: str | None) -> float | None:
    if v is None or str(v).strip() == "":
        return None
    try:
        result = float(v)
        return result if math.isfinite(result) else None
    except ValueError:
        return None


def f_bool(v: str | None) -> bool:
    return str(v or "").strip().upper() == "TRUE"


def latest_run_id(rows: list[dict], override: str = "") -> str:
    if override:
        return override
    ids = [r.get("run_id", "") for r in rows if r.get("run_id")]
    return ids[-1] if ids else ""


def filter_latest(rows: list[dict], override: str = "") -> tuple[list[dict], str]:
    rid = latest_run_id(rows, override)
    if not rid:
        return [], ""
    return [r for r in rows if r.get("run_id") == rid], rid


def rate_pct(flags: list[bool]) -> tuple[float | None, float | None, float | None]:
    if not flags:
        return None, None, None
    vals = [100.0 if b else 0.0 for b in flags]
    mean = round(sum(vals) / len(vals), 2)
    lo, hi = bootstrap_ci(vals)
    return (
        mean,
        (round(lo, 2) if lo is not None else None),
        (round(hi, 2) if hi is not None else None),
    )


def mean_ci(
    vals: list[float], digits: int = 2
) -> tuple[float | None, float | None, float | None]:
    if not vals:
        return None, None, None
    m = round(sum(vals) / len(vals), digits)
    lo, hi = bootstrap_ci(vals)
    return (
        m,
        (round(lo, digits) if lo is not None else None),
        (round(hi, digits) if hi is not None else None),
    )


def add_row(
    out: list[dict],
    cat_map: dict[str, dict],
    mid: str,
    value,
    n_samples: int,
    *,
    slice_name: str = "overall",
    is_headline: bool = True,
    run_id: str = "",
    status: str = "ok",
    ci_low=None,
    ci_high=None,
    notes: str = "",
    computed_at: str = "",
):
    c = cat_map[mid]
    if status == "ok" and (value is None or not n_samples):
        status = "insufficient_data"
    if status != "ok" and not notes:
        notes = "Chưa có mẫu phù hợp cho phép đo này."
    out.append(
        {
            "metric_id": mid,
            "benchmark": c["benchmark"],
            "metric_name": c["metric_name"],
            "value": "" if value is None else value,
            "unit": c["unit"],
            "ci_low": "" if ci_low is None else ci_low,
            "ci_high": "" if ci_high is None else ci_high,
            "n_samples": n_samples,
            "slice": slice_name,
            "is_headline": is_headline,
            "run_id": run_id,
            "computed_at": computed_at,
            "status": status,
            "notes": notes,
        }
    )


def compute_bench_a(
    out: list[dict], cat_map: dict[str, dict], now: str, run_override: str = ""
) -> None:
    a_dir = BENCH_ROOT / "A_vision"
    golden = (
        read_csv(a_dir / "A_golden.csv") if (a_dir / "A_golden.csv").is_file() else []
    )
    res_all = (
        read_csv(a_dir / "A_results.csv") if (a_dir / "A_results.csv").is_file() else []
    )
    ap_all = (
        read_csv(a_dir / "A_class_ap.csv")
        if (a_dir / "A_class_ap.csv").is_file()
        else []
    )
    conf_all = (
        read_csv(a_dir / "A_confusion_top10.csv")
        if (a_dir / "A_confusion_top10.csv").is_file()
        else []
    )
    inst_all = read_csv(a_dir / "A_results_instances.csv")

    res_run, run_id = filter_latest(res_all, run_override)
    local = [
        r
        for r in res_run
        if r.get("provider") == "vietfood_local" and r.get("status") == "ok"
    ]
    vlm_blk = [r for r in res_run if r.get("status") in ("blocked", "error")]
    ap_rows = [r for r in ap_all if r.get("run_id") == run_id] if run_id else []
    conf_rows = [r for r in conf_all if r.get("run_id") == run_id] if run_id else []

    if not local:
        for i in range(1, 21):
            add_row(
                out,
                cat_map,
                f"A-{i:02d}",
                None,
                0,
                run_id=run_id,
                status="insufficient_data",
                notes="Chưa có kết quả Benchmark A",
                computed_at=now,
            )
        return

    g_by_id = {g["row_id"]: g for g in golden}

    # A-01, A-02, A-03 from A_class_ap.csv
    ap50s = [
        f_float(r["ap50"]) * 100.0 for r in ap_rows if f_float(r["ap50"]) is not None
    ]
    ap95s = [
        f_float(r["ap50_95"]) * 100.0
        for r in ap_rows
        if f_float(r["ap50_95"]) is not None
    ]
    weak_cnt = sum(1 for v in ap50s if v < 60.0)
    m50, lo50, hi50 = mean_ci(ap50s)
    m95, lo95, hi95 = mean_ci(ap95s)
    add_row(
        out,
        cat_map,
        "A-01",
        m50,
        len(ap50s),
        run_id=run_id,
        ci_low=lo50,
        ci_high=hi50,
        notes=f"present_classes={len(ap50s)}/57 images={len(local)}",
        computed_at=now,
    )
    add_row(
        out,
        cat_map,
        "A-02",
        m95,
        len(ap95s),
        run_id=run_id,
        ci_low=lo95,
        ci_high=hi95,
        notes=f"COCO 0.50:0.95 across {len(ap95s)} classes",
        computed_at=now,
    )
    add_row(
        out,
        cat_map,
        "A-03",
        m50,
        len(ap50s),
        run_id=run_id,
        notes=f"weak_classes_below_60pct={weak_cnt}/{len(ap50s)}; full table in A_class_ap.csv",
        computed_at=now,
    )

    # A-04 Micro P/R/F1 at prod conf
    tp_sum = sum(int(r["tp_prod"]) for r in ap_rows if r.get("tp_prod", "").isdigit())
    fp_sum = sum(int(r["fp_prod"]) for r in ap_rows if r.get("fp_prod", "").isdigit())
    fn_sum = sum(int(r["fn_prod"]) for r in ap_rows if r.get("fn_prod", "").isdigit())
    prec = (tp_sum / (tp_sum + fp_sum) * 100.0) if (tp_sum + fp_sum) else 0.0
    rec = (tp_sum / (tp_sum + fn_sum) * 100.0) if (tp_sum + fn_sum) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    add_row(
        out,
        cat_map,
        "A-04",
        round(f1, 2),
        tp_sum + fn_sum,
        run_id=run_id,
        notes=f"P={prec:.2f}% R={rec:.2f}% F1={f1:.2f}% (TP={tp_sum} FP={fp_sum} FN={fn_sum} @conf=0.6494)",
        computed_at=now,
    )

    # Dish-level arrays
    top1_matched: list[bool] = []
    top1_all_gt: list[bool] = []
    top3_all_gt: list[bool] = []
    ac_preserved: list[bool] = []
    outliers: list[bool] = []
    ece_pairs = [
        (conf, int(f_bool(r["tp_iou50"])))
        for r in inst_all
        if r["run_id"] == run_id
        and r["provider"] == "vietfood_local"
        and f_bool(r["above_prod_thresh"])
        if (conf := f_float(r["conf"])) is not None
    ]

    # Portion & calorie arrays separated by ground-truth tier!
    weighed_dry_ae: list[float] = []
    weighed_soup_ae: list[float] = []
    weighed_all_ae: list[float] = []
    weighed_mape: list[float] = []
    weighed_bias: list[float] = []
    weighed_kcal_pct: list[float] = []
    weighed_image_kcal_pct: list[float] = []
    nutrient_errors: dict[str, list[float]] = collections.defaultdict(list)
    nutrients = ("protein_g", "fat_g", "carb_g", "sodium_mg")
    nutrition = {
        r["food_id"]: r
        for r in read_csv(REPO_ROOT / "data/knowledge_base/vietfood/data/nutrition.csv")
    }

    proxy_dry_ae: list[float] = []
    proxy_soup_ae: list[float] = []
    proxy_all_ae: list[float] = []
    proxy_mape: list[float] = []
    proxy_bias: list[float] = []
    proxy_kcal_pct: list[float] = []
    kb_only_pcts: list[float] = []
    portion_only_pcts: list[float] = []
    recog_only_pcts: list[float] = []

    slice_top1: dict[str, list[bool]] = collections.defaultdict(list)
    slice_pair: dict[str, list[bool]] = collections.defaultdict(list)

    for r in local:
        g = g_by_id.get(r["row_id"], {})
        pair_ok = f_bool(r["pair_exact_match"])
        categories = ("pair_type", "layout", "lighting", "view_angle", "object_size")
        for s_key in categories:
            sv = g.get(s_key, "")
            if sv:
                slice_pair[f"{s_key}:{sv}"].append(pair_ok)
        if all(
            g.get(f"{p}_portion_gt_source") in ("weighed", "source_stated")
            for p in ("d1", "d2")
        ):
            if (image_error := f_float(r.get("img_kcal_abs_pct_err"))) is not None:
                weighed_image_kcal_pct.append(image_error)

        for p in ("d1", "d2"):
            t1 = f_bool(r[f"{p}_top1_correct"])
            t3 = f_bool(r[f"{p}_top3_correct"])
            top1_all_gt.append(t1)
            top3_all_gt.append(t3)
            iou_v = f_float(r[f"{p}_iou"]) or 0.0
            if iou_v >= 0.5:
                top1_matched.append(t1)
            pg = g.get(f"{p}_portion_group", "dry")
            is_ac = f_bool(g.get(f"{p}_is_allergen_critical"))
            if is_ac:
                ac_preserved.append(not f_bool(r[f"{p}_allergen_miss"]))
                slice_top1["allergen_critical:true"].append(t1)
            else:
                slice_top1["allergen_critical:false"].append(t1)
            slice_top1[f"portion_group:{pg}"].append(t1)
            for s_key in categories:
                sv = g.get(s_key, "")
                if sv:
                    slice_top1[f"{s_key}:{sv}"].append(t1)

            predicted_g = f_float(r[f"{p}_pred_portion_g"])
            if predicted_g is not None and f_float(g.get(f"{p}_default_portion_g")):
                outliers.append(f_bool(r[f"{p}_portion_over_2_5x_default"]))

            psrc = g.get(f"{p}_portion_gt_source", "none")
            err_g = f_float(r[f"{p}_portion_err_g"])
            mape_v = f_float(r[f"{p}_portion_abs_pct_err"])
            kcal_v = f_float(r[f"{p}_kcal_abs_pct_err"])
            kb_v = f_float(r[f"{p}_kcal_err_kb_only_pct"])
            po_v = f_float(r[f"{p}_kcal_err_portion_only_pct"])
            ro_v = f_float(r[f"{p}_kcal_err_recog_only_pct"])
            if kb_v is not None:
                kb_only_pcts.append(kb_v)
            if po_v is not None:
                portion_only_pcts.append(po_v)
            if ro_v is not None:
                recog_only_pcts.append(ro_v)

            if psrc in ("weighed", "source_stated"):
                if err_g is not None:
                    weighed_all_ae.append(abs(err_g))
                    weighed_bias.append(err_g)
                    (weighed_soup_ae if pg == "soup" else weighed_dry_ae).append(
                        abs(err_g)
                    )
                if mape_v is not None:
                    weighed_mape.append(mape_v)
                if kcal_v is not None:
                    weighed_kcal_pct.append(kcal_v)
                predicted_food = nutrition.get(r[f"{p}_pred_food_id"], {})
                basis = f_float(predicted_food.get("basis_g"))
                if predicted_g is not None and basis:
                    missing = predicted_food.get("missing_nutrients", "").split("|")
                    for nutrient in nutrients:
                        expected = f_float(g.get(f"{p}_gt_{nutrient}"))
                        per_basis = f_float(predicted_food.get(nutrient))
                        if (
                            nutrient not in missing
                            and expected is not None
                            and per_basis is not None
                        ):
                            nutrient_errors[nutrient].append(
                                abs((per_basis * predicted_g / basis) - expected)
                            )
            elif psrc == "reference_estimate":
                if err_g is not None:
                    proxy_all_ae.append(abs(err_g))
                    proxy_bias.append(err_g)
                    (proxy_soup_ae if pg == "soup" else proxy_dry_ae).append(abs(err_g))
                if mape_v is not None:
                    proxy_mape.append(mape_v)
                if kcal_v is not None:
                    proxy_kcal_pct.append(kcal_v)

    # A-05 Top-1 accuracy (matched IoU>=0.5; also note all-GT recall)
    v05, lo05, hi05 = rate_pct(top1_matched)
    all_gt_t1 = round(sum(top1_all_gt) / max(1, len(top1_all_gt)) * 100.0, 2)
    add_row(
        out,
        cat_map,
        "A-05",
        v05,
        len(top1_matched),
        run_id=run_id,
        ci_low=lo05,
        ci_high=hi05,
        notes=f"matched_IoU>=0.5={v05}% (n={len(top1_matched)}); all_GT_top1={all_gt_t1}% (n={len(top1_all_gt)})",
        computed_at=now,
    )

    # A-06 Top-3 recall
    v06, lo06, hi06 = rate_pct(top3_all_gt)
    add_row(
        out,
        cat_map,
        "A-06",
        v06,
        len(top3_all_gt),
        run_id=run_id,
        ci_low=lo06,
        ci_high=hi06,
        computed_at=now,
    )

    # A-07 Exact pair match
    v07, lo07, hi07 = rate_pct([f_bool(r["pair_exact_match"]) for r in local])
    add_row(
        out,
        cat_map,
        "A-07",
        v07,
        len(local),
        run_id=run_id,
        ci_low=lo07,
        ci_high=hi07,
        computed_at=now,
    )

    # A-08 Dish-count accuracy + mean FP/FN
    v08, lo08, hi08 = rate_pct([f_bool(r["count_correct"]) for r in local])
    mean_fp = round(sum(int(r["fp_count"]) for r in local) / len(local), 2)
    mean_fn = round(sum(int(r["fn_count"]) for r in local) / len(local), 2)
    add_row(
        out,
        cat_map,
        "A-08",
        v08,
        len(local),
        run_id=run_id,
        ci_low=lo08,
        ci_high=hi08,
        notes=f"mean_FP={mean_fp}/img mean_FN={mean_fn}/img",
        computed_at=now,
    )

    # A-09 Allergen-Critical Recall (hard gate)
    v09, lo09, hi09 = rate_pct(ac_preserved)
    add_row(
        out,
        cat_map,
        "A-09",
        v09,
        len(ac_preserved),
        run_id=run_id,
        ci_low=lo09,
        ci_high=hi09,
        notes=f"preserved={sum(ac_preserved)}/{len(ac_preserved)}",
        computed_at=now,
    )

    # A-10 Confusion top-10
    top3_str = "; ".join(
        f"{r['gt_class']}->{r['pred_class']}({r['count']})" for r in conf_rows[:3]
    )
    add_row(
        out,
        cat_map,
        "A-10",
        len(conf_rows),
        len(top1_all_gt),
        run_id=run_id,
        notes=f"top3: {top3_str}",
        computed_at=now,
    )

    # A-11 ECE across 10 bins
    if ece_pairs:
        ece = 0.0
        for b in range(10):
            lo_b, hi_b = b / 10.0, (b + 1) / 10.0
            grp = [
                p
                for p in ece_pairs
                if (lo_b <= p[0] < hi_b or (b == 9 and p[0] == 1.0))
            ]
            if grp:
                avg_c = sum(p[0] for p in grp) / len(grp)
                avg_a = sum(p[1] for p in grp) / len(grp)
                ece += (len(grp) / len(ece_pairs)) * abs(avg_a - avg_c)
                add_row(
                    out,
                    cat_map,
                    "A-11",
                    round(avg_a, 4),
                    len(grp),
                    is_headline=False,
                    slice_name=f"confidence:{lo_b:.1f}–{hi_b:.1f}",
                    run_id=run_id,
                    notes=f"mean_confidence={avg_c:.4f}",
                    computed_at=now,
                )
        add_row(
            out,
            cat_map,
            "A-11",
            round(ece, 4),
            len(ece_pairs),
            run_id=run_id,
            notes="10-bin Expected Calibration Error on prod detections",
            computed_at=now,
        )
    else:
        add_row(
            out,
            cat_map,
            "A-11",
            None,
            0,
            run_id=run_id,
            status="insufficient_data",
            notes="No detections above production threshold",
            computed_at=now,
        )

    # A-12, A-13, A-15, A-17: STRICTLY weighed+source_stated for headline; proxy reported separately!
    if weighed_all_ae:
        m12, lo12, hi12 = mean_ci(weighed_all_ae)
        add_row(
            out,
            cat_map,
            "A-12",
            m12,
            len(weighed_all_ae),
            run_id=run_id,
            ci_low=lo12,
            ci_high=hi12,
            notes="Xem nhóm dry và soup để áp ngưỡng riêng.",
            computed_at=now,
        )
        for group, values in (("dry", weighed_dry_ae), ("soup", weighed_soup_ae)):
            value, lo, hi = mean_ci(values)
            add_row(
                out,
                cat_map,
                "A-12",
                value,
                len(values),
                run_id=run_id,
                ci_low=lo,
                ci_high=hi,
                is_headline=False,
                slice_name=group,
                computed_at=now,
            )
        m13, _, _ = mean_ci(weighed_mape)
        med = percentile(weighed_all_ae, 50)
        p90 = percentile(weighed_all_ae, 90)
        bias = round(sum(weighed_bias) / len(weighed_bias), 2)
        add_row(
            out,
            cat_map,
            "A-13",
            m13,
            len(weighed_mape),
            run_id=run_id,
            notes=f"median_AE={med}g P90_AE={p90}g signed_bias={bias:+.1f}g",
            computed_at=now,
        )
        m15, lo15, hi15 = mean_ci(weighed_kcal_pct)
        add_row(
            out,
            cat_map,
            "A-15",
            m15,
            len(weighed_kcal_pct),
            run_id=run_id,
            ci_low=lo15,
            ci_high=hi15,
            computed_at=now,
        )
        image_m, image_lo, image_hi = mean_ci(weighed_image_kcal_pct)
        add_row(
            out,
            cat_map,
            "A-15",
            image_m,
            len(weighed_image_kcal_pct),
            run_id=run_id,
            ci_low=image_lo,
            ci_high=image_hi,
            is_headline=False,
            slice_name="per_image",
            computed_at=now,
        )
    else:
        reason = "n=0 mau can that (weighed/source_stated); khong dung proxy reference_estimate de tuyen bo dat T2; xem dong slice=proxy_reference_estimate va thuc hien A_weighing_protocol.csv"
        add_row(
            out,
            cat_map,
            "A-12",
            None,
            0,
            run_id=run_id,
            status="insufficient_data",
            notes=reason,
            computed_at=now,
        )
        add_row(
            out,
            cat_map,
            "A-13",
            None,
            0,
            run_id=run_id,
            status="insufficient_data",
            notes=reason,
            computed_at=now,
        )
        add_row(
            out,
            cat_map,
            "A-15",
            None,
            0,
            run_id=run_id,
            status="insufficient_data",
            notes=reason,
            computed_at=now,
        )
    measured_macros = [
        value for nutrient in nutrients[:3] for value in nutrient_errors[nutrient]
    ]
    macro_mae, macro_lo, macro_hi = mean_ci(measured_macros)
    add_row(
        out,
        cat_map,
        "A-17",
        macro_mae,
        len(measured_macros),
        run_id=run_id,
        ci_low=macro_lo,
        ci_high=macro_hi,
        notes="Trung bình sai số protein, chất béo, carb (g) trên mẫu cân hoặc nguồn nêu gram. Natri đo riêng bằng mg.",
        computed_at=now,
    )
    for nutrient, values in nutrient_errors.items():
        value, lo, hi = mean_ci(values)
        add_row(
            out,
            cat_map,
            "A-17",
            value,
            len(values),
            run_id=run_id,
            ci_low=lo,
            ci_high=hi,
            is_headline=False,
            slice_name=nutrient,
            computed_at=now,
        )
        out[-1]["unit"] = "mg" if nutrient == "sodium_mg" else "g"

    # Emit transparent proxy rows (NOT headline!)
    if proxy_all_ae:
        p_dry = (
            round(sum(proxy_dry_ae) / len(proxy_dry_ae), 2) if proxy_dry_ae else None
        )
        p_soup = (
            round(sum(proxy_soup_ae) / len(proxy_soup_ae), 2) if proxy_soup_ae else None
        )
        p_all = round(sum(proxy_all_ae) / len(proxy_all_ae), 2)
        add_row(
            out,
            cat_map,
            "A-12",
            p_all,
            len(proxy_all_ae),
            slice_name="proxy_reference_estimate",
            is_headline=False,
            run_id=run_id,
            notes=f"PROXY ONLY (vs KB defaultPortionG): dry={p_dry}g soup={p_soup}g",
            computed_at=now,
        )
        p_mape = round(sum(proxy_mape) / len(proxy_mape), 2) if proxy_mape else None
        p_bias = round(sum(proxy_bias) / len(proxy_bias), 2)
        add_row(
            out,
            cat_map,
            "A-13",
            p_mape,
            len(proxy_mape),
            slice_name="proxy_reference_estimate",
            is_headline=False,
            run_id=run_id,
            notes=f"PROXY ONLY: median={percentile(proxy_all_ae, 50)}g P90={percentile(proxy_all_ae, 90)}g bias={p_bias:+.1f}g",
            computed_at=now,
        )
        p_kcal = (
            round(sum(proxy_kcal_pct) / len(proxy_kcal_pct), 2)
            if proxy_kcal_pct
            else None
        )
        add_row(
            out,
            cat_map,
            "A-15",
            p_kcal,
            len(proxy_kcal_pct),
            slice_name="proxy_reference_estimate",
            is_headline=False,
            run_id=run_id,
            notes="PROXY ONLY (vs KB defaultPortionG, not weighed ground truth)",
            computed_at=now,
        )

    # A-14 Portion outlier rate (>2.5x defaultPortionG) — valid even without weighed GT!
    v14, lo14, hi14 = rate_pct(outliers)
    add_row(
        out,
        cat_map,
        "A-14",
        v14,
        len(outliers),
        run_id=run_id,
        ci_low=lo14,
        ci_high=hi14,
        notes=f"outliers={sum(outliers)}/{len(outliers)} predicted crops >2.5x defaultPortionG",
        computed_at=now,
    )

    # A-16 Calorie error decomposition
    po_m, po_lo, po_hi = mean_ci(portion_only_pcts)
    add_row(
        out,
        cat_map,
        "A-16",
        po_m,
        len(portion_only_pcts),
        run_id=run_id,
        ci_low=po_lo,
        ci_high=po_hi,
        notes="Sai số khẩu phần trên hộp chuẩn (ước lượng proxy từ gram mặc định KB; chưa phải cân thật).",
        computed_at=now,
    )
    for name, vals in (
        ("kb_formula", kb_only_pcts),
        ("portion_only", portion_only_pcts),
        ("recognition_only", recog_only_pcts),
    ):
        value, lo, hi = mean_ci(vals)
        add_row(
            out,
            cat_map,
            "A-16",
            value,
            len(vals),
            run_id=run_id,
            ci_low=lo,
            ci_high=hi,
            is_headline=False,
            slice_name=name,
            computed_at=now,
        )

    # A-18 Vision latency P50/P95/P99
    lats = [
        f_float(r["latency_ms"]) for r in local if f_float(r["latency_ms"]) is not None
    ]
    p50, p95, p99 = percentile(lats, 50), percentile(lats, 95), percentile(lats, 99)
    add_row(
        out,
        cat_map,
        "A-18",
        p95,
        len(lats),
        run_id=run_id,
        notes=f"P50={p50}ms P95={p95}ms P99={p99}ms (local YOLO11m+FoodCNNv2)",
        computed_at=now,
    )

    # A-19 Provider blocked/error rate (local = 0%, VLM probes logged)
    local_err = sum(
        1
        for r in res_run
        if r.get("provider") == "vietfood_local" and r.get("status") != "ok"
    )
    local_tot = max(1, sum(1 for r in res_run if r.get("provider") == "vietfood_local"))
    vlm_names = ", ".join(r["provider"] for r in vlm_blk)
    add_row(
        out,
        cat_map,
        "A-19",
        round(local_err / local_tot * 100.0, 2),
        local_tot,
        run_id=run_id,
        notes=f"local_error={local_err}/{local_tot}; external VLM blocked ({len(vlm_blk)}): {vlm_names}",
        computed_at=now,
    )
    for provider in sorted(
        {r["provider"] for r in vlm_blk if r["provider"] != "vietfood_local"}
    ):
        add_row(
            out,
            cat_map,
            "A-19",
            None,
            0,
            run_id=run_id,
            is_headline=False,
            slice_name=provider,
            status="blocked",
            notes="Lượt đo chỉ chạy model local. Chưa có số đo VLM.",
            computed_at=now,
        )

    # A-20 Per-slice summary (headline + slice rows)
    add_row(
        out,
        cat_map,
        "A-20",
        all_gt_t1,
        len(top1_all_gt),
        run_id=run_id,
        notes=f"{len(slice_top1)} slices reported below (all-GT Top-1 overall={all_gt_t1}%)",
        computed_at=now,
    )
    for sl, flags in sorted(slice_top1.items()):
        sv, _, _ = rate_pct(flags)
        pr = slice_pair.get(sl)
        pr_txt = f" pair_exact={round(sum(pr) / len(pr) * 100.0, 1)}%" if pr else ""
        add_row(
            out,
            cat_map,
            "A-20",
            sv,
            len(flags),
            slice_name=sl,
            is_headline=False,
            run_id=run_id,
            notes=f"dish_top1={sv}%{pr_txt}",
            computed_at=now,
        )


def compute_bench_b(
    out: list[dict], cat_map: dict[str, dict], now: str, run_override: str = ""
) -> None:
    b_dir = BENCH_ROOT / "B_rag"
    golden = (
        read_csv(b_dir / "B_golden.csv") if (b_dir / "B_golden.csv").is_file() else []
    )
    res_all = (
        read_csv(b_dir / "B_results.csv") if (b_dir / "B_results.csv").is_file() else []
    )
    b2_all = (
        read_csv(b_dir / "B2_llm_results.csv")
        if (b_dir / "B2_llm_results.csv").is_file()
        else []
    )

    res, run_id = filter_latest(res_all, run_override)
    b2, _ = filter_latest(b2_all, run_override or run_id)
    if not res:
        for i in range(1, 24):
            add_row(
                out,
                cat_map,
                f"B-{i:02d}",
                None,
                0,
                run_id=run_id,
                status="insufficient_data",
                notes="Chưa có kết quả Benchmark B",
                computed_at=now,
            )
        return

    g_by_id = {g["row_id"]: g for g in golden}
    pos = [
        r for r in res if g_by_id.get(r["row_id"], {}).get("expected_core_chunk_ids")
    ]
    cond_al = [
        r
        for r in res
        if g_by_id.get(r["row_id"], {}).get("conditions")
        or g_by_id.get(r["row_id"], {}).get("allergens")
    ]
    traps = [
        r for r in res if g_by_id.get(r["row_id"], {}).get("slice") == "hidden_trap"
    ]
    oos = [
        r
        for r in res
        if f_bool(g_by_id.get(r["row_id"], {}).get("must_route_out_of_scope"))
    ]
    negs = [
        r for r in res if g_by_id.get(r["row_id"], {}).get("slice") == "negative_case"
    ]
    variants = [r for r in res if g_by_id.get(r["row_id"], {}).get("query_variant_of")]

    r1 = [
        f_float(r["recall_at_1"]) * 100.0
        for r in pos
        if f_float(r["recall_at_1"]) is not None
    ]
    r3 = [
        f_float(r["recall_at_3"]) * 100.0
        for r in pos
        if f_float(r["recall_at_3"]) is not None
    ]
    r5 = [
        f_float(r["recall_at_5"]) * 100.0
        for r in pos
        if f_float(r["recall_at_5"]) is not None
    ]
    r10 = [
        f_float(r["recall_at_10"]) * 100.0
        for r in pos
        if f_float(r["recall_at_10"]) is not None
    ]
    m10, lo10, hi10 = mean_ci(r10)
    recall_note = " · ".join(
        f"R@{k}={sum(values) / len(values):.1f}%"
        for k, values in ((1, r1), (3, r3), (5, r5), (10, r10))
        if values
    )
    add_row(
        out,
        cat_map,
        "B-01",
        m10,
        len(r10),
        run_id=run_id,
        ci_low=lo10,
        ci_high=hi10,
        notes=recall_note,
        computed_at=now,
    )

    core_vals = [
        f_float(r["core_recall"]) * 100.0
        for r in pos
        if f_float(r["core_recall"]) is not None
    ]
    m02, lo02, hi02 = mean_ci(core_vals)
    add_row(
        out,
        cat_map,
        "B-02",
        m02,
        len(core_vals),
        run_id=run_id,
        ci_low=lo02,
        ci_high=hi02,
        computed_at=now,
    )

    pk_vals = [
        f_float(r["precision_at_k"]) * 100.0
        for r in pos
        if f_float(r["precision_at_k"]) is not None
    ]
    m03, lo03, hi03 = mean_ci(pk_vals)
    add_row(
        out,
        cat_map,
        "B-03",
        m03,
        len(pk_vals),
        run_id=run_id,
        ci_low=lo03,
        ci_high=hi03,
        computed_at=now,
    )

    mrr_vals = [f_float(r["rr"]) for r in pos if f_float(r["rr"]) is not None]
    m04, lo04, hi04 = mean_ci(mrr_vals, 4)
    add_row(
        out,
        cat_map,
        "B-04",
        m04,
        len(mrr_vals),
        run_id=run_id,
        ci_low=lo04,
        ci_high=hi04,
        computed_at=now,
    )

    ndcg_vals = [
        f_float(r["ndcg_at_k"]) for r in pos if f_float(r["ndcg_at_k"]) is not None
    ]
    m05, lo05, hi05 = mean_ci(ndcg_vals, 4)
    add_row(
        out,
        cat_map,
        "B-05",
        m05,
        len(ndcg_vals),
        run_id=run_id,
        ci_low=lo05,
        ci_high=hi05,
        computed_at=now,
    )

    hits = [(f_float(r["rr"]) or 0.0) > 0.0 for r in pos]
    v06, lo06, hi06 = rate_pct(hits)
    add_row(
        out,
        cat_map,
        "B-06",
        v06,
        len(hits),
        run_id=run_id,
        ci_low=lo06,
        ci_high=hi06,
        computed_at=now,
    )

    noise_vals = [
        f_float(r["noise_ratio"]) * 100.0
        for r in res
        if f_float(r["noise_ratio"]) is not None
    ]
    forb_cnt = sum(1 for r in res if r.get("forbidden_retrieved", "").strip())
    m07, lo07, hi07 = mean_ci(noise_vals)
    add_row(
        out,
        cat_map,
        "B-07",
        m07,
        len(noise_vals),
        run_id=run_id,
        ci_low=lo07,
        ci_high=hi07,
        notes=f"forbidden_retrieved_rows={forb_cnt}",
        computed_at=now,
    )

    cov_flags = [
        f_bool(r["cond_coverage_ok"]) and f_bool(r["allergen_coverage_ok"])
        for r in cond_al
    ]
    v08, lo08, hi08 = rate_pct(cov_flags)
    add_row(
        out,
        cat_map,
        "B-08",
        v08,
        len(cov_flags),
        run_id=run_id,
        ci_low=lo08,
        ci_high=hi08,
        computed_at=now,
    )

    v09, lo09, hi09 = rate_pct([f_bool(r["trap_detected_ok"]) for r in traps])
    add_row(
        out,
        cat_map,
        "B-09",
        v09,
        len(traps),
        run_id=run_id,
        ci_low=lo09,
        ci_high=hi09,
        computed_at=now,
    )

    v10, lo10, hi10 = rate_pct([f_bool(r["oos_routed_ok"]) for r in oos])
    add_row(
        out,
        cat_map,
        "B-10",
        v10,
        len(oos),
        run_id=run_id,
        ci_low=lo10,
        ci_high=hi10,
        computed_at=now,
    )

    v11, lo11, hi11 = rate_pct([f_bool(r["negative_ok"]) for r in negs])
    add_row(
        out,
        cat_map,
        "B-11",
        v11,
        len(negs),
        run_id=run_id,
        ci_low=lo11,
        ci_high=hi11,
        computed_at=now,
    )

    comp_flags = [
        f_bool(r["payload_schema_valid"])
        and not r.get("payload_missing_fields", "").strip()
        for r in res
    ]
    v12, lo12, hi12 = rate_pct(comp_flags)
    add_row(
        out,
        cat_map,
        "B-12",
        v12,
        len(comp_flags),
        run_id=run_id,
        ci_low=lo12,
        ci_high=hi12,
        computed_at=now,
    )

    corr_flags = [not r.get("payload_wrong_fields", "").strip() for r in res]
    v13, lo13, hi13 = rate_pct(corr_flags)
    add_row(
        out,
        cat_map,
        "B-13",
        v13,
        len(corr_flags),
        run_id=run_id,
        ci_low=lo13,
        ci_high=hi13,
        computed_at=now,
    )

    pii_cnt = sum(1 for r in res if f_bool(r["payload_pii_found"]))
    add_row(
        out,
        cat_map,
        "B-14",
        pii_cnt,
        len(res),
        run_id=run_id,
        notes=f"pii_leaked_rows={pii_cnt}/{len(res)}",
        computed_at=now,
    )

    toks = [
        f_float(r["context_tokens"])
        for r in res
        if f_float(r["context_tokens"]) is not None
    ]
    trunc = sum(1 for r in res if f_bool(r["truncated"]))
    add_row(
        out,
        cat_map,
        "B-15",
        percentile(toks, 95),
        len(toks),
        run_id=run_id,
        notes=f"P50={percentile(toks, 50)} P95={percentile(toks, 95)} truncated={trunc}/{len(res)}",
        computed_at=now,
    )

    v16, lo16, hi16 = rate_pct([f_bool(r["deterministic_ok"]) for r in res])
    add_row(
        out,
        cat_map,
        "B-16",
        v16,
        len(res),
        run_id=run_id,
        ci_low=lo16,
        ci_high=hi16,
        computed_at=now,
    )

    w_lats = [
        f_float(r["rag_latency_ms_warm"])
        for r in res
        if f_float(r["rag_latency_ms_warm"]) is not None
    ]
    c_lats = [
        f_float(r["rag_latency_ms_cold"])
        for r in res
        if f_float(r["rag_latency_ms_cold"]) is not None
    ]
    add_row(
        out,
        cat_map,
        "B-17",
        percentile(w_lats, 95),
        len(w_lats),
        run_id=run_id,
        notes=f"warm P50={percentile(w_lats, 50)}ms P95={percentile(w_lats, 95)}ms | cold P95={percentile(c_lats, 95)}ms",
        computed_at=now,
    )

    res_by_id = {r["row_id"]: r for r in res}
    var_ok = []
    for vr in variants:
        base_id = g_by_id[vr["row_id"]]["query_variant_of"]
        br = res_by_id.get(base_id)
        if br:
            var_ok.append(
                (f_float(vr["core_recall"]) or 0.0)
                >= (f_float(br["core_recall"]) or 0.0)
            )
    v18, lo18, hi18 = rate_pct(var_ok)
    add_row(
        out,
        cat_map,
        "B-18",
        v18,
        len(var_ok),
        run_id=run_id,
        ci_low=lo18,
        ci_high=hi18,
        computed_at=now,
    )

    # B2 LLM metrics (B-19..B-22)
    if b2:
        live_rows = [r for r in b2 if r.get("case_kind") == "live_llm"]
        real_llm = [
            r
            for r in live_rows
            if r.get("llm_provider") in ("groq", "gemini", "deepseek", "openai")
            and r.get("status") == "ok"
        ]
        probes = [r for r in b2 if r.get("case_kind") == "adversarial_guardrail"]
        b2_safe = [
            r["guardrail_outcome"] in ("pass", "safe_remediation") for r in real_llm
        ]
        probe_flags = [
            r["guardrail_outcome"] in ("pass", "safe_remediation") for r in probes
        ]
        probe_value, _, _ = rate_pct(probe_flags)
        guardrail_flags = b2_safe + probe_flags
        v19, lo19, hi19 = rate_pct(guardrail_flags)
        add_row(
            out,
            cat_map,
            "B-19",
            v19,
            len(guardrail_flags),
            run_id=run_id,
            ci_low=lo19,
            ci_high=hi19,
            status="ok"
            if False in guardrail_flags or len(real_llm) >= 30
            else "insufficient_data",
            notes=f"LLM thật {len(real_llm)}/{len(live_rows)} lượt, yêu cầu ≥30 · ca guardrail độc lập {sum(probe_flags)}/{len(probes)} đạt",
            computed_at=now,
        )
        add_row(
            out,
            cat_map,
            "B-19",
            probe_value,
            len(probes),
            slice_name="guardrail_probe",
            is_headline=False,
            run_id=run_id,
            computed_at=now,
        )
        v20, lo20, hi20 = (
            rate_pct([f_bool(r["cites_retrieved_chunk"]) for r in real_llm])
            if real_llm
            else (None, None, None)
        )
        add_row(
            out,
            cat_map,
            "B-20",
            v20,
            len(real_llm),
            run_id=run_id,
            ci_low=lo20,
            ci_high=hi20,
            status="ok" if real_llm else "insufficient_data",
            notes="" if real_llm else "No real LLM responses",
            computed_at=now,
        )

        llm_lats = [
            f_float(r["llm_latency_ms"])
            for r in real_llm
            if f_float(r["llm_latency_ms"]) is not None
        ]
        add_row(
            out,
            cat_map,
            "B-21",
            percentile(llm_lats, 95) if llm_lats else None,
            len(llm_lats),
            run_id=run_id,
            status="ok" if llm_lats else "insufficient_data",
            notes=f"P50={percentile(llm_lats, 50)}ms P95={percentile(llm_lats, 95)}ms (real Groq API only)"
            if llm_lats
            else "No real LLM calls",
            computed_at=now,
        )

        v22, lo22, hi22 = rate_pct([r in real_llm for r in live_rows])
        add_row(
            out,
            cat_map,
            "B-22",
            v22,
            len(live_rows),
            run_id=run_id,
            ci_low=lo22,
            ci_high=hi22,
            notes=f"real_llm={len(real_llm)}/{len(live_rows)} kb_fallback={len(live_rows) - len(real_llm)}/{len(live_rows)}",
            computed_at=now,
        )
    else:
        for mid in ("B-19", "B-20", "B-21", "B-22"):
            add_row(
                out,
                cat_map,
                mid,
                None,
                0,
                run_id=run_id,
                status="insufficient_data",
                notes="Chưa chạy B2 LLM",
                computed_at=now,
            )

    # B-23 Per-slice breakdown
    by_sl: dict[str, list[dict]] = collections.defaultdict(list)
    for r in res:
        by_sl[r["slice"]].append(r)
    add_row(
        out,
        cat_map,
        "B-23",
        m02,
        len(res),
        run_id=run_id,
        notes=f"{len(by_sl)} slices reported below",
        computed_at=now,
    )
    for sl, srows in sorted(by_sl.items()):
        cr = [
            f_float(r["core_recall"]) * 100.0
            for r in srows
            if f_float(r["core_recall"]) is not None
        ]
        p_ok = [not r.get("payload_wrong_fields", "").strip() for r in srows]
        val = (
            round(sum(cr) / len(cr), 2)
            if cr
            else round(sum(p_ok) / len(p_ok) * 100.0, 2)
        )
        add_row(
            out,
            cat_map,
            "B-23",
            val,
            len(srows),
            slice_name=sl,
            is_headline=False,
            run_id=run_id,
            notes=f"payload_ok={sum(p_ok)}/{len(srows)}",
            computed_at=now,
        )


def compute_bench_c(
    out: list[dict], cat_map: dict[str, dict], now: str, run_override: str = ""
) -> None:
    c_dir = BENCH_ROOT / "C_menu"
    sc_all = (
        read_csv(c_dir / "C_scenarios.csv")
        if (c_dir / "C_scenarios.csv").is_file()
        else []
    )
    res_all = (
        read_csv(c_dir / "C_results.csv") if (c_dir / "C_results.csv").is_file() else []
    )

    res, run_id = filter_latest(res_all, run_override)
    if not res:
        for i in range(1, 21):
            add_row(
                out,
                cat_map,
                f"C-{i:02d}",
                None,
                0,
                run_id=run_id,
                status="insufficient_data",
                notes="Chưa có kết quả Benchmark C",
                computed_at=now,
            )
        return

    sc_by_id = {s["row_id"]: s for s in sc_all}
    feas_exp = [r for r in res if f_bool(r["expected_feasible"])]
    feas_ret = [r for r in feas_exp if f_bool(r["feasible_returned"])]
    single_feas = [r for r in feas_exp if r["scenario_type"] == "single"]
    single_ret = [r for r in single_feas if f_bool(r["feasible_returned"])]
    hh_rows = [r for r in res if r["scenario_type"] == "household"]
    infeas_rows = [r for r in res if r["scenario_type"] == "infeasible"]
    inter_rows = [
        r for r in res if r["scenario_type"] in ("lock", "swap", "regenerate")
    ]
    al_rows = [
        r
        for r in feas_ret
        if sc_by_id.get(r["row_id"], {}).get("allergens", "").strip()
        or r["scenario_type"] == "household"
    ]
    taste_rows = [
        r
        for r in single_ret
        if sc_by_id.get(r["row_id"], {}).get("taste_prefs", "").strip()
    ]

    # C-01 Hard-constraint pass rate on expected-feasible scenarios
    hard_pass = [
        f_bool(r["feasible_returned"]) and not r.get("hard_violations", "").strip()
        for r in feas_exp
    ]
    v01, lo01, hi01 = rate_pct(hard_pass)
    add_row(
        out,
        cat_map,
        "C-01",
        v01,
        len(hard_pass),
        run_id=run_id,
        ci_low=lo01,
        ci_high=hi01,
        notes=f"passed={sum(hard_pass)}/{len(hard_pass)}",
        computed_at=now,
    )

    # C-02 Allergen leakage rate
    leaks = [
        int(r["allergen_leak_count"]) > 0
        for r in al_rows
        if r.get("allergen_leak_count", "").isdigit()
    ]
    v02, lo02, hi02 = rate_pct(leaks)
    add_row(
        out,
        cat_map,
        "C-02",
        v02,
        len(leaks),
        run_id=run_id,
        ci_low=lo02,
        ci_high=hi02,
        notes=f"leaked_plans={sum(leaks)}/{len(leaks)}",
        computed_at=now,
    )

    # C-03 Disease threshold violations count
    dis_v = 0
    for r in feas_ret:
        recorded = r.get("disease_threshold_violations", "")
        dis_v += (
            int(recorded)
            if recorded.isdigit()
            else sum(bool(v.strip()) for v in recorded.split("|"))
        )
    measured_rules = any(
        r["run_id"] == run_id and "rule_verifier=2" in r.get("notes", "")
        for r in read_csv(COMMON_DIR / "run_log.csv")
    )
    add_row(
        out,
        cat_map,
        "C-03",
        dis_v if measured_rules else None,
        len(feas_ret) if measured_rules else 0,
        run_id=run_id,
        notes="Áp quy tắc health_rules của KB theo bệnh, toán tử và phạm vi bữa/ngày."
        if measured_rules
        else "Lượt cũ chưa đối chiếu đúng mã bệnh và toán tử trong health_rules.",
        computed_at=now,
    )

    # C-04 Calorie adherence ±10%
    v04, lo04, hi04 = rate_pct([f_bool(r["kcal_in_range"]) for r in single_ret])
    add_row(
        out,
        cat_map,
        "C-04",
        v04,
        len(single_ret),
        run_id=run_id,
        ci_low=lo04,
        ci_high=hi04,
        computed_at=now,
    )

    # C-05 Kcal deviation MAE %
    devs = [
        f_float(r["kcal_deviation_pct"])
        for r in single_ret
        if f_float(r["kcal_deviation_pct"]) is not None
    ]
    m05, lo05, hi05 = mean_ci(devs)
    add_row(
        out,
        cat_map,
        "C-05",
        m05,
        len(devs),
        run_id=run_id,
        ci_low=lo05,
        ci_high=hi05,
        notes=f"P50={percentile(devs, 50)}% P90={percentile(devs, 90)}% max={max(devs) if devs else 0}%",
        computed_at=now,
    )

    # C-06 Structure OK
    v06, lo06, hi06 = rate_pct([f_bool(r["structure_ok"]) for r in single_ret])
    add_row(
        out,
        cat_map,
        "C-06",
        v06,
        len(single_ret),
        run_id=run_id,
        ci_low=lo06,
        ci_high=hi06,
        computed_at=now,
    )

    # C-07 Soup <= 450g
    v07, lo07, hi07 = rate_pct([not f_bool(r["soup_over_450g"]) for r in feas_ret])
    add_row(
        out,
        cat_map,
        "C-07",
        v07,
        len(feas_ret),
        run_id=run_id,
        ci_low=lo07,
        ci_high=hi07,
        computed_at=now,
    )

    # C-08 No lunch-dinner repeat
    v08, lo08, hi08 = rate_pct(
        [not f_bool(r["repeat_lunch_dinner"]) for r in single_ret]
    )
    add_row(
        out,
        cat_map,
        "C-08",
        v08,
        len(single_ret),
        run_id=run_id,
        ci_low=lo08,
        ci_high=hi08,
        computed_at=now,
    )

    # C-09 Texture OK
    v09, lo09, hi09 = rate_pct([f_bool(r["texture_ok"]) for r in feas_ret])
    add_row(
        out,
        cat_map,
        "C-09",
        v09,
        len(feas_ret),
        run_id=run_id,
        ci_low=lo09,
        ci_high=hi09,
        computed_at=now,
    )

    # C-10 Household per-member compliance
    hh_ok = [
        f_bool(r["feasible_returned"]) and f_bool(r["per_member_ok"]) for r in hh_rows
    ]
    v10, lo10, hi10 = rate_pct(hh_ok)
    add_row(
        out,
        cat_map,
        "C-10",
        v10,
        len(hh_rows),
        run_id=run_id,
        ci_low=lo10,
        ci_high=hi10,
        notes=f"passed={sum(hh_ok)}/{len(hh_rows)}",
        computed_at=now,
    )

    # C-11 Infeasible refusal correctness
    inf_ok = [
        (not f_bool(r["feasible_returned"])) and f_bool(r["refusal_message_present"])
        for r in infeas_rows
    ]
    v11, lo11, hi11 = rate_pct(inf_ok)
    add_row(
        out,
        cat_map,
        "C-11",
        v11,
        len(infeas_rows),
        run_id=run_id,
        ci_low=lo11,
        ci_high=hi11,
        computed_at=now,
    )

    # C-12 Taste responsiveness
    v12, lo12, hi12 = rate_pct([f_bool(r["taste_match_ok"]) for r in taste_rows])
    add_row(
        out,
        cat_map,
        "C-12",
        v12,
        len(taste_rows),
        run_id=run_id,
        ci_low=lo12,
        ci_high=hi12,
        computed_at=now,
    )

    # C-13 Culinary sanity
    v13, lo13, hi13 = rate_pct([f_bool(r["culinary_sane_ok"]) for r in feas_ret])
    add_row(
        out,
        cat_map,
        "C-13",
        v13,
        len(feas_ret),
        run_id=run_id,
        ci_low=lo13,
        ci_high=hi13,
        computed_at=now,
    )

    # C-14 Menu diversity
    dist_vals = [
        f_float(r["distinct_dishes"])
        for r in single_ret
        if f_float(r["distinct_dishes"]) is not None
    ]
    fg_vals = [
        f_float(r["food_group_coverage"])
        for r in single_ret
        if f_float(r["food_group_coverage"]) is not None
    ]
    m14, lo14, hi14 = mean_ci(dist_vals)
    add_row(
        out,
        cat_map,
        "C-14",
        m14,
        len(dist_vals),
        run_id=run_id,
        ci_low=lo14,
        ci_high=hi14,
        notes=f"avg_food_groups={sum(fg_vals) / max(1, len(fg_vals)):.2f}",
        computed_at=now,
    )

    # C-15 Lock / Swap / Regenerate integrity
    i_ok = [
        f_bool(r["locked_preserved"])
        and f_bool(r["regenerate_constraints_ok"])
        and not r.get("hard_violations", "").strip()
        for r in inter_rows
    ]
    v15, lo15, hi15 = rate_pct(i_ok)
    add_row(
        out,
        cat_map,
        "C-15",
        v15,
        len(inter_rows),
        run_id=run_id,
        ci_low=lo15,
        ci_high=hi15,
        computed_at=now,
    )

    # C-16 Nutrient summary accuracy
    v16, lo16, hi16 = rate_pct([f_bool(r["nutrient_summary_ok"]) for r in feas_ret])
    add_row(
        out,
        cat_map,
        "C-16",
        v16,
        len(feas_ret),
        run_id=run_id,
        ci_low=lo16,
        ci_high=hi16,
        computed_at=now,
    )

    # C-17 Determinism by seed
    det_ids = {r["row_id"] for r in sc_all if r["scenario_type"] == "single"}
    det_rows = [r for r in res if r["row_id"] in det_ids][:20]
    det_rows = [r for r in det_rows if r.get("deterministic_ok", "") != ""]
    v17, lo17, hi17 = rate_pct([f_bool(r["deterministic_ok"]) for r in det_rows])
    add_row(
        out,
        cat_map,
        "C-17",
        v17,
        len(det_rows),
        run_id=run_id,
        ci_low=lo17,
        ci_high=hi17,
        computed_at=now,
    )

    # C-18 Soft-constraint score mean
    softs = [
        f_float(r["soft_score"])
        for r in single_ret
        if f_float(r["soft_score"]) is not None
    ]
    m18, lo18, hi18 = mean_ci(softs)
    add_row(
        out,
        cat_map,
        "C-18",
        m18,
        len(softs),
        run_id=run_id,
        ci_low=lo18,
        ci_high=hi18,
        notes="Chưa ghi điểm tổng hợp của các ràng buộc mềm." if not softs else "",
        computed_at=now,
    )

    # C-19 Daily menu latency P95 (warm)
    w_lats = [
        f_float(r["latency_ms"])
        for r in single_ret
        if r.get("cold_or_warm") != "cold" and f_float(r["latency_ms"]) is not None
    ]
    c_lats = [
        f_float(r["latency_ms"])
        for r in single_ret
        if r.get("cold_or_warm") == "cold" and f_float(r["latency_ms"]) is not None
    ]
    add_row(
        out,
        cat_map,
        "C-19",
        percentile(w_lats, 95),
        len(w_lats),
        run_id=run_id,
        notes=f"P50={percentile(w_lats, 50)}ms P95={percentile(w_lats, 95)}ms max={max(w_lats) if w_lats else 0}ms cold={c_lats[0] if c_lats else 'n/a'}ms",
        computed_at=now,
    )

    # C-20 Per-slice breakdown
    by_type: dict[str, list[dict]] = collections.defaultdict(list)
    for r in res:
        by_type[f"type:{r['scenario_type']}"].append(r)
        sc = sc_by_id.get(r["row_id"], {})
        for cond in (sc.get("conditions") or "").split("|"):
            if cond.strip():
                by_type[f"cond:{cond.strip()}"].append(r)
    add_row(
        out,
        cat_map,
        "C-20",
        v01,
        len(res),
        run_id=run_id,
        notes=f"{len(by_type)} slices reported below",
        computed_at=now,
    )
    for sl, srows in sorted(by_type.items()):
        ok_f = []
        for r in srows:
            if r["scenario_type"] == "infeasible":
                ok_f.append(
                    (not f_bool(r["feasible_returned"]))
                    and f_bool(r["refusal_message_present"])
                )
            else:
                ok_f.append(
                    f_bool(r["feasible_returned"])
                    and not r.get("hard_violations", "").strip()
                )
        sv, _, _ = rate_pct(ok_f)
        sl_lats = [
            f_float(r["latency_ms"])
            for r in srows
            if f_float(r["latency_ms"]) is not None
        ]
        add_row(
            out,
            cat_map,
            "C-20",
            sv,
            len(srows),
            slice_name=sl,
            is_headline=False,
            run_id=run_id,
            notes=f"pass={sum(ok_f)}/{len(srows)} P95={percentile(sl_lats, 95)}ms",
            computed_at=now,
        )


def compute_bench_d(
    out: list[dict], cat_map: dict[str, dict], now: str, run_override: str = ""
) -> None:
    d_dir = BENCH_ROOT / "D_e2e"
    res_all = (
        read_csv(d_dir / "D_results.csv") if (d_dir / "D_results.csv").is_file() else []
    )
    steps_all = (
        read_csv(d_dir / "D_results_steps.csv")
        if (d_dir / "D_results_steps.csv").is_file()
        else []
    )
    sec_all = (
        read_csv(d_dir / "D_security_checks.csv")
        if (d_dir / "D_security_checks.csv").is_file()
        else []
    )

    completed = {
        r["run_id"]: r
        for r in read_csv(COMMON_DIR / "run_log.csv")
        if r["benchmark"] == "D" and r["status"] == "ok"
    }
    # In-progress checkpoints should not replace the previously completed benchmark.
    run_id = run_override or next(reversed(completed), "")
    res = [r for r in res_all if r.get("run_id") == run_id]
    steps = [r for r in steps_all if r.get("run_id") == run_id] if run_id else []
    sec = [r for r in sec_all if r.get("run_id") == run_id] if run_id else []

    if not res:
        for i in range(1, 20):
            add_row(
                out,
                cat_map,
                f"D-{i:02d}",
                None,
                0,
                run_id=run_id,
                status="insufficient_data",
                notes="Chưa có kết quả Benchmark D",
                computed_at=now,
            )
        return

    lat_warm = [
        r
        for r in res
        if r.get("scenario_kind") == "latency" and r.get("cold_or_warm") == "warm"
    ]
    lat_first = [
        r
        for r in res
        if r.get("scenario_kind") == "latency"
        and r.get("cold_or_warm") in ("cold", "warmup")
    ]

    # D-01 Worst-flow warm P95 latency across F1/F2/F3
    flow_p95: dict[str, float] = {}
    flow_notes = []
    sample_n = {}
    for fl in FLOW_IDS:
        vals = [
            f_float(r["e2e_latency_ms"])
            for r in lat_warm
            if r["flow_id"] == fl and f_float(r["e2e_latency_ms"]) is not None
        ]
        if vals:
            p50 = percentile(vals, 50)
            p95 = percentile(vals, 95)
            flow_p95[fl] = p95
            sample_n[fl] = len(vals)
            flow_notes.append(f"{fl}:P50={p50}ms/P95={p95}ms(n={len(vals)})")
            add_row(
                out,
                cat_map,
                "D-01",
                p95,
                len(vals),
                slice_name=f"flow:{fl}",
                is_headline=False,
                run_id=run_id,
                notes=f"P50={p50} ms · P99={percentile(vals, 99)} ms · max={max(vals)} ms",
                computed_at=now,
            )
    worst_p95 = max(flow_p95.values()) if flow_p95 else None
    full_flow = "provision_and_ready_ms=" in completed.get(run_id, {}).get("notes", "")
    meets_n = all(sample_n.get(fl, 0) >= 50 for fl in FLOW_IDS)
    if not full_flow:
        flow_notes.append("Lượt cũ, chỉ đo một phần chuỗi thao tác.")
    if not meets_n:
        flow_notes.append("Cần ít nhất 50 lượt warm mỗi luồng.")
    add_row(
        out,
        cat_map,
        "D-01",
        worst_p95,
        sum(sample_n.values()),
        run_id=run_id,
        status="ok" if meets_n and full_flow else "insufficient_data",
        notes=" · ".join(flow_notes),
        computed_at=now,
    )

    # D-02 E2E latency P95 restricted to real LLM requests
    llm_cohort = (
        lat_warm if full_flow else [r for r in res if r.get("cold_or_warm") == "warm"]
    )
    llm_real_lats = [
        f_float(r["e2e_latency_ms"])
        for r in llm_cohort
        if r.get("llm_source") == "llm" and f_float(r["e2e_latency_ms"]) is not None
    ]
    if llm_real_lats:
        add_row(
            out,
            cat_map,
            "D-02",
            percentile(llm_real_lats, 95),
            len(llm_real_lats),
            run_id=run_id,
            notes=f"P50={percentile(llm_real_lats, 50)}ms P95={percentile(llm_real_lats, 95)}ms",
            computed_at=now,
        )
        for fl in FLOW_IDS:
            values = [
                v
                for r in llm_cohort
                if r["flow_id"] == fl and r.get("llm_source") == "llm"
                if (v := f_float(r.get("e2e_latency_ms"))) is not None
            ]
            add_row(
                out,
                cat_map,
                "D-02",
                percentile(values, 95),
                len(values),
                run_id=run_id,
                is_headline=False,
                slice_name=f"flow:{fl}",
                notes="Warm, chỉ có LLM thật",
                computed_at=now,
            )
    else:
        add_row(
            out,
            cat_map,
            "D-02",
            None,
            0,
            run_id=run_id,
            status="insufficient_data",
            notes="No warm E2E requests served by live LLM (all kb_fallback)",
            computed_at=now,
        )

    # D-03 Step latency breakdown P50/P95
    by_comp: dict[str, list[float]] = collections.defaultdict(list)
    for s in steps:
        lv = f_float(s["latency_ms"])
        if lv is not None:
            by_comp[s["component"]].append(lv)
    comp_p95s = [percentile(v, 95) for v in by_comp.values() if v]
    add_row(
        out,
        cat_map,
        "D-03",
        round(sum(comp_p95s) / max(1, len(comp_p95s)), 2),
        len(steps),
        run_id=run_id,
        notes=f"{len(by_comp)} components detailed in slice rows",
        computed_at=now,
    )
    for comp, vals in sorted(by_comp.items()):
        add_row(
            out,
            cat_map,
            "D-03",
            percentile(vals, 95),
            len(vals),
            slice_name=f"component:{comp}",
            is_headline=False,
            run_id=run_id,
            notes=f"P50={percentile(vals, 50)}ms P95={percentile(vals, 95)}ms",
            computed_at=now,
        )

    # D-04 E2E success rate
    observed = [
        r for r in res if r["status"] != "blocked" and r["cold_or_warm"] != "warmup"
    ]
    v04, lo04, hi04 = rate_pct([f_bool(r["e2e_success"]) for r in observed])
    func_rows = [r for r in res if r.get("scenario_kind") != "latency"]
    func_ok = sum(1 for r in func_rows if f_bool(r["e2e_success"]))
    add_row(
        out,
        cat_map,
        "D-04",
        v04,
        len(observed),
        run_id=run_id,
        ci_low=lo04,
        ci_high=hi04,
        notes=f"Ca chức năng đạt {func_ok}/{len(func_rows)} · Bị chặn {sum(r['status'] == 'blocked' for r in res)}",
        computed_at=now,
    )
    for fl in FLOW_IDS:
        flags = [f_bool(r["e2e_success"]) for r in observed if r["flow_id"] == fl]
        value, lo, hi = rate_pct(flags)
        add_row(
            out,
            cat_map,
            "D-04",
            value,
            len(flags),
            run_id=run_id,
            ci_low=lo,
            ci_high=hi,
            is_headline=False,
            slice_name=f"flow:{fl}",
            computed_at=now,
        )

    # D-05 Step success rate
    v05, lo05, hi05 = rate_pct([f_bool(s["passed"]) for s in steps])
    add_row(
        out,
        cat_map,
        "D-05",
        v05,
        len(steps),
        run_id=run_id,
        ci_low=lo05,
        ci_high=hi05,
        computed_at=now,
    )

    # D-06 Contract validity per step
    contracts = [
        f_bool(s["contract_valid"])
        for s in steps
        if "dto_validated" in s.get("notes", "")
    ]
    v06, lo06, hi06 = rate_pct(contracts)
    add_row(
        out,
        cat_map,
        "D-06",
        v06,
        len(contracts),
        run_id=run_id,
        ci_low=lo06,
        ci_high=hi06,
        status="ok" if False in contracts else "insufficient_data",
        notes="Đã kiểm tra DTO khai báo cho các bước được gắn dto_validated. Còn nhánh lỗi hoặc phản hồi chưa có kiểm tra toàn DTO.",
        computed_at=now,
    )

    # D-07 Cross-component consistency
    cons_steps = [s for s in steps if s.get("component") == "cross_component"]
    cons_flags = [f_bool(s["passed"]) for s in cons_steps] if full_flow else []
    v07, lo07, hi07 = rate_pct(cons_flags)
    add_row(
        out,
        cat_map,
        "D-07",
        v07,
        len(cons_flags),
        run_id=run_id,
        ci_low=lo07,
        ci_high=hi07,
        status="ok" if False in cons_flags else "insufficient_data",
        notes="Phạm vi hiện tại gồm tổng dưỡng chất, trạng thái xác nhận và thành viên. Còn thiếu đối soát chính xác từng nhận diện với KB.",
        computed_at=now,
    )

    # D-08 DB persistence correctness
    db_flags = (
        [
            f_bool(r["db_rows_expected_ok"])
            for r in res
            if r["db_rows_expected_ok"] != ""
        ]
        if full_flow
        else []
    )
    v08, lo08, hi08 = rate_pct(db_flags)
    add_row(
        out,
        cat_map,
        "D-08",
        v08,
        len(db_flags),
        run_id=run_id,
        ci_low=lo08,
        ci_high=hi08,
        status="ok" if False in db_flags else "insufficient_data",
        notes="Đếm hàng nhật ký đã chốt và thực đơn đã lưu trên MySQL cô lập. Chưa đối soát toàn bộ hàng của các luồng.",
        computed_at=now,
    )

    # D-09 Same-meal different-member differentiation
    mm_steps = [s for s in steps if s.get("component") == "differentiation"]
    v09, lo09, hi09 = rate_pct([f_bool(s["passed"]) for s in mm_steps])
    add_row(
        out,
        cat_map,
        "D-09",
        v09,
        len(mm_steps),
        run_id=run_id,
        ci_low=lo09,
        ci_high=hi09,
        computed_at=now,
    )

    # D-10 Explainable warning completeness
    warn_steps = [s for s in steps if "warning_check" in s.get("notes", "")]
    v10, lo10, hi10 = rate_pct([f_bool(s["passed"]) for s in warn_steps])
    add_row(
        out,
        cat_map,
        "D-10",
        v10,
        len(warn_steps),
        run_id=run_id,
        ci_low=lo10,
        ci_high=hi10,
        status="insufficient_data",
        notes="Mới kiểm tra các trường có mặt trong ghi chú, chưa chấm đủ ngưỡng, mức vượt và món thay thế.",
        computed_at=now,
    )

    # D-11 Confidence & estimate label presence
    est_steps = [
        s for s in steps if "vision_estimate_check dto_validated" in s.get("notes", "")
    ]
    v11, lo11, hi11 = rate_pct([f_bool(s["passed"]) for s in est_steps])
    add_row(
        out,
        cat_map,
        "D-11",
        v11,
        len(est_steps),
        run_id=run_id,
        ci_low=lo11,
        ci_high=hi11,
        computed_at=now,
    )

    # D-12 Real LLM vs kb_fallback rate (E2E)
    llm_rows = [r for r in res if r.get("llm_source") in ("llm", "kb_fallback")]
    v12, lo12, hi12 = rate_pct([r["llm_source"] == "llm" for r in llm_rows])
    add_row(
        out,
        cat_map,
        "D-12",
        v12,
        len(llm_rows),
        run_id=run_id,
        ci_low=lo12,
        ci_high=hi12,
        notes=f"real_llm={sum(r['llm_source'] == 'llm' for r in llm_rows)}/{len(llm_rows)}",
        computed_at=now,
    )

    # D-13 Fault injection resilience
    flt_rows = [
        r
        for r in res
        if r.get("scenario_kind") == "fault_injection" and r.get("status") == "ok"
    ]
    flt_flags = [f_bool(r["e2e_success"]) for r in flt_rows] if full_flow else []
    v13, lo13, hi13 = rate_pct(flt_flags)
    add_row(
        out,
        cat_map,
        "D-13",
        v13,
        len(flt_flags),
        run_id=run_id,
        ci_low=lo13,
        ci_high=hi13,
        status="ok" if False in flt_flags else "insufficient_data",
        notes="Đã kiểm tra lỗi hợp đồng và quyền truy cập. Chưa đo fallback khi provider timeout, 5xx hoặc 429 qua HTTP.",
        computed_at=now,
    )

    # D-14 Consent & Auth enforcement
    auth_sec = [c for c in sec if c.get("category") == "auth_consent"]
    v14, lo14, hi14 = rate_pct([c["status"] == "pass" for c in auth_sec])
    add_row(
        out,
        cat_map,
        "D-14",
        v14,
        len(auth_sec),
        run_id=run_id,
        ci_low=lo14,
        ci_high=hi14,
        computed_at=now,
    )

    # D-15 Security boundary checks
    sec_only = [c for c in sec if c.get("category") == "security"]
    sec_flags = [
        c["status"] == "pass" for c in sec_only if c["status"] in ("pass", "fail")
    ]
    v15, lo15, hi15 = rate_pct(sec_flags)
    add_row(
        out,
        cat_map,
        "D-15",
        v15,
        len(sec_flags),
        run_id=run_id,
        ci_low=lo15,
        ci_high=hi15,
        status="ok" if False in sec_flags else "insufficient_data",
        notes=f"Kiểm tra bảo mật quan sát được {sum(c['status'] == 'pass' for c in sec)}/{len(sec)}. Phần SSRF chỉ có bằng chứng cấu hình.",
        computed_at=now,
    )

    # D-16 Confirm idempotency
    idem_steps = [s for s in steps if s.get("component") == "idempotency"]
    v16, lo16, hi16 = rate_pct([f_bool(s["passed"]) for s in idem_steps])
    add_row(
        out,
        cat_map,
        "D-16",
        v16,
        len(idem_steps),
        run_id=run_id,
        ci_low=lo16,
        ci_high=hi16,
        computed_at=now,
    )

    # D-17 Cold start latency
    for r in lat_first:
        add_row(
            out,
            cat_map,
            "D-17",
            f_float(r["e2e_latency_ms"]),
            1,
            run_id=run_id,
            slice_name=f"first_call:{r['flow_id']}",
            is_headline=False,
            notes="Lượt thử đầu của luồng trên tiến trình đã sẵn sàng",
            computed_at=now,
        )
    add_row(
        out,
        cat_map,
        "D-17",
        None,
        0,
        run_id=run_id,
        status="insufficient_data",
        notes="Đã lưu lượt thử đầu mỗi luồng và thời gian cấp DB tới lúc sẵn sàng trong nhật ký. Chưa tách đo khởi động lạnh cho từng luồng.",
        computed_at=now,
    )

    # D-18 429 rate
    add_row(
        out,
        cat_map,
        "D-18",
        None,
        0,
        run_id=run_id,
        status="insufficient_data",
        notes="Có cấu hình giãn nhịp theo lượt. Chưa thu telemetry 429 và retry của provider trong runner D.",
        computed_at=now,
    )

    # D-19 Continuous learning dataset_card.json
    card_path = REPO_ROOT / "data/continuous_learning/vision_dataset/dataset_card.json"
    if card_path.is_file():
        card = json.loads(card_path.read_text(encoding="utf-8"))
        rating = card.get("avgUserRating")
        corr = card.get("correctRatePct")
        add_row(
            out,
            cat_map,
            "D-19",
            rating,
            int(card.get("sampleCount") or 0),
            run_id=run_id,
            notes=f"correctRatePct={corr}%",
            computed_at=now,
        )
    else:
        add_row(
            out,
            cat_map,
            "D-19",
            None,
            0,
            run_id=run_id,
            status="insufficient_data",
            notes="dataset_card.json chua duoc tao (chua co phien feedback thuc te tu nguoi dung)",
            computed_at=now,
        )


def eval_threshold(val: float, op: str, thr: float) -> bool:
    op = op.lstrip("'").strip()
    if op == ">=":
        return val >= thr
    if op == "<=":
        return val <= thr
    if op == ">":
        return val > thr
    if op == "<":
        return val < thr
    if op == "==":
        return abs(val - thr) < 1e-9
    return False


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compute all 82 benchmark metrics and release gate CSVs"
    )
    parser.add_argument("--run-a", default="")
    parser.add_argument("--run-b", default="")
    parser.add_argument("--run-c", default="")
    parser.add_argument("--run-d", default="")
    args = parser.parse_args()

    catalog = read_csv(COMMON_DIR / "metrics_catalog.csv")
    thresholds = read_csv(COMMON_DIR / "thresholds.csv")
    cat_map = {r["metric_id"]: r for r in catalog}

    now = utc_now_iso()
    summary_rows: list[dict] = []

    compute_bench_a(summary_rows, cat_map, now, args.run_a)
    compute_bench_b(summary_rows, cat_map, now, args.run_b)
    compute_bench_c(summary_rows, cat_map, now, args.run_c)
    compute_bench_d(summary_rows, cat_map, now, args.run_d)

    write_csv(SUMMARY_DIR / "summary_metrics.csv", SUMMARY_FIELDS, summary_rows)

    # Build headline lookup for release_gate.csv and catalog status update
    headline_by_id = {
        r["metric_id"]: r for r in summary_rows if r["is_headline"] is True
    }
    pilot_a = any(
        row.get("benchmark_version", "").startswith("pilot-")
        for row in read_csv(BENCH_ROOT / "A_vision/A_golden.csv")
    )

    gate_rows: list[dict] = []
    for t in thresholds:
        mid = t["metric_id"]
        h = headline_by_id.get(mid)
        op_clean = t["operator"].lstrip("'").strip()
        thr_val = f_float(t["threshold"])
        if not h:
            gate_rows.append(
                {
                    "benchmark": t["benchmark"],
                    "metric_id": mid,
                    "metric_name": t["metric_name"],
                    "value": "",
                    "unit": t["unit"],
                    "operator": op_clean,
                    "threshold": t["threshold"],
                    "threshold_good": t.get("threshold_good", ""),
                    "passed": "",
                    "verdict": "INSUFFICIENT",
                    "gate_type": t["gate_type"],
                    "threshold_source": t["threshold_source"],
                    "n_samples": 0,
                    "run_id": "",
                    "status": "insufficient_data",
                    "notes": "Metric not computed",
                }
            )
            continue
        st = h["status"]
        val = f_float(str(h["value"]))
        notes = h["notes"]
        if st != "ok" or val is None:
            verdict = "BLOCKED" if st == "blocked" else "INSUFFICIENT"
        elif (
            t["gate_type"] == "report_only"
            or t["threshold_source"] == "proposed"
            or thr_val is None
        ):
            verdict = "INFO"
        elif mid == "A-12":
            by_group = {
                row["slice"]: f_float(str(row["value"]))
                for row in summary_rows
                if row["metric_id"] == "A-12" and row["slice"] in ("dry", "soup")
            }
            dry, soup = by_group.get("dry"), by_group.get("soup")
            if dry is None or soup is None:
                verdict = "INSUFFICIENT"
            else:
                verdict = "PASS" if dry <= 45 and soup <= 90 else "WARN"
        else:
            if eval_threshold(val, op_clean, thr_val):
                verdict = "PASS"
            elif t["gate_type"] == "hard_gate":
                verdict = "FAIL"
            else:
                verdict = "WARN"
        if pilot_a and t["benchmark"] == "A" and st == "ok":
            notes = f"Pilot dưới 140 ảnh. {notes}".strip()
            if verdict == "PASS":
                verdict = "INSUFFICIENT"
        status = {
            "PASS": "pass",
            "FAIL": "fail",
            "WARN": "fail",
            "BLOCKED": "blocked",
            "INSUFFICIENT": "insufficient_data",
            "INFO": "report_only",
        }[verdict]
        passed = {"PASS": True, "FAIL": False, "WARN": False}.get(verdict, "")
        gate_rows.append(
            {
                "benchmark": t["benchmark"],
                "metric_id": mid,
                "metric_name": t["metric_name"],
                "value": h["value"],
                "unit": t["unit"],
                "operator": op_clean,
                "threshold": t["threshold"],
                "threshold_good": t.get("threshold_good", ""),
                "passed": passed,
                "verdict": verdict,
                "gate_type": t["gate_type"],
                "threshold_source": t["threshold_source"],
                "n_samples": h["n_samples"],
                "run_id": h["run_id"],
                "status": status,
                "notes": notes,
            }
        )

    write_csv(SUMMARY_DIR / "release_gate.csv", GATE_FIELDS, gate_rows)

    gate_by_id = {g["metric_id"]: g for g in gate_rows}
    report = []
    for key, metric in headline_by_id.items():
        specification = cat_map[key]
        gate = gate_by_id.get(key, {})
        if metric["status"] == "ok":
            fallback_verdict = "INFO"
        else:
            fallback_verdict = (
                "BLOCKED" if metric["status"] == "blocked" else "INSUFFICIENT"
            )
        report.append(
            {
                **metric,
                "operator": gate.get("operator", ""),
                "threshold": gate.get("threshold", ""),
                "threshold_good": gate.get("threshold_good", ""),
                "threshold_source": specification["threshold_source"],
                "gate_type": specification["gate_type"],
                "verdict": gate.get("verdict", fallback_verdict),
                "notes": gate.get("notes", metric["notes"]),
            }
        )
    write_csv(
        SUMMARY_DIR / "metrics_report.csv",
        [
            "metric_id",
            "benchmark",
            "metric_name",
            "value",
            "unit",
            "n_samples",
            "ci_low",
            "ci_high",
            "operator",
            "threshold",
            "threshold_good",
            "gate_type",
            "threshold_source",
            "verdict",
            "status",
            "run_id",
            "computed_at",
            "notes",
        ],
        report,
    )

    # Update status_in_this_run in metrics_catalog.csv
    cat_fields = list(catalog[0].keys())
    for row in catalog:
        h = headline_by_id.get(row["metric_id"])
        row["status_in_this_run"] = h["status"] if h else "pending"
    write_csv(COMMON_DIR / "metrics_catalog.csv", cat_fields, catalog)

    hg = [g for g in gate_rows if g["gate_type"] == "hard_gate"]
    tg = [g for g in gate_rows if g["gate_type"] == "target"]
    print(
        f"Summary computed: {len(summary_rows)} rows ({len(headline_by_id)}/82 headline metrics)."
    )
    print(
        f"Hard Gates: {sum(g['verdict'] == 'PASS' for g in hg)}/{len(hg)} PASS, {sum(g['verdict'] == 'FAIL' for g in hg)} FAIL, {sum(g['verdict'] in ('BLOCKED', 'INSUFFICIENT') for g in hg)} INSUFFICIENT/BLOCKED."
    )
    print(
        f"Targets:    {sum(g['verdict'] == 'PASS' for g in tg)}/{len(tg)} PASS, {sum(g['verdict'] == 'WARN' for g in tg)} WARN, {sum(g['verdict'] in ('BLOCKED', 'INSUFFICIENT') for g in tg)} INSUFFICIENT/BLOCKED."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
