"""Run Benchmark A (Vision Recognition + Portion Estimation + Calorie Decomposition)
using NutriPlan's real local YOLO11m + FoodCNNv2 adapter (`ai/src/vision/vietfood_adapter.py`).

Outputs:
  - benchmarks/A_vision/A_results.csv
  - benchmarks/A_vision/A_results_instances.csv
  - benchmarks/A_vision/A_class_ap.csv
  - benchmarks/A_vision/A_confusion_top10.csv
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import random
import sys
import time
import uuid
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BENCH_ROOT.parent
BACKEND_DIR = REPO_ROOT / "backend"
sys.path.insert(0, str(BENCH_ROOT))
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from common.csv_utils import (
    append_csv,
    log_run,
    read_csv,
    require_frozen,
    utc_now_iso,
    write_csv,
)
from A_vision.tools.finalize_bench_a import calc_nut

A_DIR = BENCH_ROOT / "A_vision"
GOLDEN_PATH = A_DIR / "A_golden.csv"
INST_GT_PATH = A_DIR / "A_instances_gt.csv"
RES_PATH = A_DIR / "A_results.csv"
RES_INST_PATH = A_DIR / "A_results_instances.csv"
CLASS_AP_PATH = A_DIR / "A_class_ap.csv"
CONF_TOP10_PATH = A_DIR / "A_confusion_top10.csv"

PROD_CONF = 0.6494140625

A_RESULT_FIELDS = [
    "row_id",
    "benchmark_version",
    "run_id",
    "provider",
    "model_version",
    "latency_ms",
    "status",
    "blocked_reason",
    "num_pred_dishes",
    "pair_exact_match",
    "count_correct",
    "fp_count",
    "fn_count",
    "extra_pred_detections",
    # Dish 1
    "d1_pred_class",
    "d1_pred_food_id",
    "d1_top1_conf",
    "d1_top3_classes",
    "d1_bbox_pred",
    "d1_iou",
    "d1_top1_correct",
    "d1_top3_correct",
    "d1_pred_portion_g",
    "d1_gtbox_pred_portion_g",
    "d1_portion_err_g",
    "d1_portion_abs_pct_err",
    "d1_portion_over_2_5x_default",
    "d1_pred_kcal",
    "d1_kcal_abs_pct_err",
    "d1_kcal_err_kb_only_pct",
    "d1_kcal_err_portion_only_pct",
    "d1_kcal_err_recog_only_pct",
    "d1_pred_allergens",
    "d1_allergen_miss",
    "d1_conf_bin",
    # Dish 2
    "d2_pred_class",
    "d2_pred_food_id",
    "d2_top1_conf",
    "d2_top3_classes",
    "d2_bbox_pred",
    "d2_iou",
    "d2_top1_correct",
    "d2_top3_correct",
    "d2_pred_portion_g",
    "d2_gtbox_pred_portion_g",
    "d2_portion_err_g",
    "d2_portion_abs_pct_err",
    "d2_portion_over_2_5x_default",
    "d2_pred_kcal",
    "d2_kcal_abs_pct_err",
    "d2_kcal_err_kb_only_pct",
    "d2_kcal_err_portion_only_pct",
    "d2_kcal_err_recog_only_pct",
    "d2_pred_allergens",
    "d2_allergen_miss",
    "d2_conf_bin",
    # Image-level calories
    "img_gt_kcal",
    "img_pred_kcal",
    "img_kcal_abs_pct_err",
]

A_INST_FIELDS = [
    "row_id",
    "run_id",
    "provider",
    "det_idx",
    "class_name",
    "class_id",
    "conf",
    "above_prod_thresh",
    "bbox_xyxy_norm",
    "matched_gt_id",
    "iou",
    "tp_iou50",
    "fp_iou50",
]

A_CLASS_AP_FIELDS = [
    "run_id",
    "class_id",
    "class_name",
    "food_id",
    "gt_instances",
    "pred_instances_prod",
    "tp_prod",
    "fp_prod",
    "fn_prod",
    "precision_prod",
    "recall_prod",
    "ap50",
    "ap50_95",
    "is_allergen_critical",
    "low_sample",
    "status",
]

A_CONF_FIELDS = [
    "run_id",
    "rank",
    "gt_class",
    "pred_class",
    "count",
    "pct_of_gt_class",
    "allergen_risk",
]


def parse_bbox(s: str) -> list[float]:
    parts = [float(x.strip()) for x in s.split(",") if x.strip()]
    return parts if len(parts) == 4 else [0.0, 0.0, 0.0, 0.0]


def iou_xyxy(a: list[float], b: list[float]) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    iw = max(0.0, x2 - x1)
    ih = max(0.0, y2 - y1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    aa = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    bb = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    denom = aa + bb - inter
    return inter / denom if denom > 0 else 0.0


def conf_bin(c: float | None) -> str:
    if c is None:
        return "none"
    idx = min(9, max(0, int(c * 10)))
    return f"{idx / 10:.1f}-{(idx + 1) / 10:.1f}"


def load_kb_maps():
    mp = json.loads(
        (REPO_ROOT / "data/knowledge_base/vietfood/data/model_mapping.json").read_text(
            encoding="utf-8"
        )
    )
    cfg = json.loads(
        (REPO_ROOT / "ai/models/vietfood/config.json").read_text(encoding="utf-8")
    )
    sup_ids = set(cfg["recognition"]["supported_class_ids"])

    nut_by_fid: dict[str, dict] = {}
    with (REPO_ROOT / "data/knowledge_base/vietfood/data/nutrition.csv").open(
        encoding="utf-8-sig"
    ) as f:
        for row in csv.DictReader(f):
            nut_by_fid[row["food_id"]] = row

    al_by_fid: dict[str, set[str]] = {}
    with (REPO_ROOT / "data/knowledge_base/vietfood/data/food_allergens.csv").open(
        encoding="utf-8-sig"
    ) as f:
        for row in csv.DictReader(f):
            if row.get("status") in ("contains", "possible"):
                al_by_fid.setdefault(row["food_id"], set()).add(row["allergen_code"])

    cls_meta: dict[str, dict] = {}
    cls_by_id: dict[int, dict] = {}
    for e in mp["entries"]:
        cid = e["dataset_class_id"]
        if cid not in sup_ids or not e.get("supported_output"):
            continue
        cands = e.get("candidate_food_ids") or []
        fid = cands[0] if cands else ""
        al_set: set[str] = set()
        for cf in cands:
            al_set |= al_by_fid.get(cf, set())
        nut = nut_by_fid.get(fid, {})
        kcal_100 = calc_nut(nut, "kcal", 100)
        meta = {
            "class_id": cid,
            "class_name": e["model_label"],
            "food_id": fid,
            "allergens": sorted(al_set),
            "kcal_per_100g": kcal_100 if kcal_100 != "" else None,
            "is_allergen_critical": len(al_set) > 0,
        }
        cls_meta[e["model_label"]] = meta
        cls_by_id[cid] = meta
    return cls_meta, cls_by_id, nut_by_fid, sup_ids


def compute_ap_for_class(
    gt_by_img: dict[str, list[list[float]]],
    preds: list[tuple[str, float, list[float]]],
    iou_thr: float,
) -> float | None:
    total_gt = sum(len(v) for v in gt_by_img.values())
    if total_gt == 0:
        return None
    if not preds:
        return 0.0
    preds_sorted = sorted(preds, key=lambda x: -x[1])
    matched = {img: [False] * len(boxes) for img, boxes in gt_by_img.items()}
    tps = []
    fps = []
    for img_id, _score, pbox in preds_sorted:
        gboxes = gt_by_img.get(img_id, [])
        best_iou = 0.0
        best_j = -1
        for j, gbox in enumerate(gboxes):
            if matched[img_id][j]:
                continue
            ov = iou_xyxy(pbox, gbox)
            if ov > best_iou:
                best_iou = ov
                best_j = j
        if best_iou >= iou_thr and best_j >= 0:
            matched[img_id][best_j] = True
            tps.append(1)
            fps.append(0)
        else:
            tps.append(0)
            fps.append(1)
    # 101-point COCO interpolation
    cum_tp = 0
    cum_fp = 0
    recalls = []
    precisions = []
    for tp, fp in zip(tps, fps):
        cum_tp += tp
        cum_fp += fp
        recalls.append(cum_tp / total_gt)
        precisions.append(cum_tp / max(1, cum_tp + cum_fp))
    # Envelope
    for i in range(len(precisions) - 2, -1, -1):
        precisions[i] = max(precisions[i], precisions[i + 1])
    ap = 0.0
    for r_thr in [i / 100.0 for i in range(101)]:
        p_at_r = 0.0
        for r, p in zip(recalls, precisions):
            if r >= r_thr:
                p_at_r = p
                break
        ap += p_at_r / 101.0
    return round(ap, 6)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run Benchmark A Vision evaluation on frozen A_golden.csv"
    )
    parser.add_argument("--run-id", default=f"benchA_{uuid.uuid4().hex[:8]}")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--slice", default="")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    version = require_frozen("A_vision")
    golden = read_csv(GOLDEN_PATH)
    if args.slice:
        golden = [
            r
            for r in golden
            if args.slice
            in (
                r["pair_type"],
                r["layout"],
                r["lighting"],
                r["view_angle"],
                r.get("object_size"),
            )
        ]
    if args.limit > 0:
        random.Random(args.seed).shuffle(golden)
        golden = golden[: args.limit]
    if not golden:
        parser.error("No eligible images in the selected slice")

    earlier = [r for r in read_csv(RES_PATH) if r["run_id"] == args.run_id]
    if earlier and not args.resume:
        parser.error("Run ID already exists. Choose another ID or pass --resume.")
    done_ids: set[str] = set()
    for r in earlier:
        if r["provider"] == "vietfood_local" and r["status"] == "ok":
            done_ids.add(r["row_id"])
    if done_ids - {r["row_id"] for r in golden}:
        parser.error("Use the same slice, limit and seed to resume this run")

    cls_meta, cls_by_id, nut_by_fid, sup_ids = load_kb_maps()

    # Use the same local CPU inference configuration as the deployed backend.
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    import torch

    from app.services import vietfood

    adapter = vietfood._model()
    model_ver = "YOLO11m+FoodCNNv2/" + adapter.model_info["recognition_sha256"][:12]
    device = "cpu"

    # Warm up 1 image so latency distribution reflects steady-state inference
    if golden:
        first_img = A_DIR / golden[0]["image_file"]
        if first_img.is_file():
            adapter.predict(first_img)

    started = utc_now_iso()
    res_rows: list[dict] = []
    inst_rows: list[dict] = []

    # Accumulators for standard COCO AP across all 57 classes
    gt_boxes_by_class: dict[str, dict[str, list[list[float]]]] = (
        collections.defaultdict(lambda: collections.defaultdict(list))
    )
    raw_preds_by_class: dict[str, list[tuple[str, float, list[float]]]] = (
        collections.defaultdict(list)
    )
    prod_counts_by_class: dict[str, dict[str, int]] = collections.defaultdict(
        lambda: {"pred": 0, "tp": 0, "fp": 0, "fn": 0}
    )
    confusion_counts: collections.Counter = collections.Counter()
    gt_class_totals: collections.Counter = collections.Counter()
    earlier_by_id = {r["row_id"]: r for r in earlier if r["row_id"] in done_ids}
    for detection in read_csv(RES_INST_PATH):
        if detection["run_id"] != args.run_id or detection["row_id"] not in done_ids:
            continue
        label = detection["class_name"]
        raw_preds_by_class[label].append(
            (
                detection["row_id"],
                float(detection["conf"]),
                parse_bbox(detection["bbox_xyxy_norm"]),
            )
        )
        if detection["above_prod_thresh"] == "TRUE":
            prod_counts_by_class[label]["pred"] += 1
            key = "tp" if detection["tp_iou50"] == "TRUE" else "fp"
            prod_counts_by_class[label][key] += 1

    for row in golden:
        rid = row["row_id"]
        img_path = A_DIR / row["image_file"]
        if not img_path.is_file():
            continue

        gt_items = [
            {
                "slot": "d1",
                "gt_id": f"{rid}_d1",
                "class_name": row["d1_class_name"],
                "food_id": row["d1_food_id"],
                "bbox": parse_bbox(row["d1_bbox_xyxy_norm"]),
                "allergens": set(x for x in row["d1_allergens"].split("|") if x),
                "is_ac": row["d1_is_allergen_critical"] == "TRUE",
                "default_g": float(row["d1_default_portion_g"])
                if row["d1_default_portion_g"]
                else 0.0,
                "gt_g": float(row["d1_gt_portion_g"])
                if row["d1_gt_portion_g"]
                else None,
                "gt_kcal": float(row["d1_gt_kcal"]) if row["d1_gt_kcal"] else None,
                "kcal_100": calc_nut(
                    nut_by_fid.get(row["d1_food_id"], {}), "kcal", 100
                ),
            },
            {
                "slot": "d2",
                "gt_id": f"{rid}_d2",
                "class_name": row["d2_class_name"],
                "food_id": row["d2_food_id"],
                "bbox": parse_bbox(row["d2_bbox_xyxy_norm"]),
                "allergens": set(x for x in row["d2_allergens"].split("|") if x),
                "is_ac": row["d2_is_allergen_critical"] == "TRUE",
                "default_g": float(row["d2_default_portion_g"])
                if row["d2_default_portion_g"]
                else 0.0,
                "gt_g": float(row["d2_gt_portion_g"])
                if row["d2_gt_portion_g"]
                else None,
                "gt_kcal": float(row["d2_gt_kcal"]) if row["d2_gt_kcal"] else None,
                "kcal_100": calc_nut(
                    nut_by_fid.get(row["d2_food_id"], {}), "kcal", 100
                ),
            },
        ]
        for g in gt_items:
            gt_boxes_by_class[g["class_name"]][rid].append(g["bbox"])
            gt_class_totals[g["class_name"]] += 1
        if rid in done_ids:
            for gt in gt_items:
                predicted = earlier_by_id[rid][f"{gt['slot']}_pred_class"] or "<MISSED>"
                if predicted != gt["class_name"]:
                    prod_counts_by_class[gt["class_name"]]["fn"] += 1
                    confusion_counts[(gt["class_name"], predicted)] += 1
            continue

        t0 = time.perf_counter()
        image = adapter._image(img_path)
        w, h = image.size
        yolo_res = adapter.detector.predict(
            source=image,
            imgsz=640,
            rect=False,
            conf=0.01,
            iou=0.7,
            agnostic_nms=False,
            max_det=300,
            augment=False,
            half=adapter.device.type == "cuda",
            device=device,
            verbose=False,
        )[0]

        raw_dets: list[dict] = []
        prod_dets: list[dict] = []
        with torch.inference_mode():
            for box in yolo_res.boxes:
                cid = int(box.cls.item())
                score = float(box.conf.item())
                if cid not in sup_ids:
                    continue
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].cpu().tolist()]
                x1, x2 = max(0.0, min(w, x1)), max(0.0, min(w, x2))
                y1, y2 = max(0.0, min(h, y1)), max(0.0, min(h, y2))
                if x2 <= x1 or y2 <= y1:
                    continue
                norm_box = [
                    round(x1 / w, 4),
                    round(y1 / h, 4),
                    round(x2 / w, 4),
                    round(y2 / h, 4),
                ]
                cname = cls_by_id[cid]["class_name"]
                det = {
                    "class_id": cid,
                    "class_name": cname,
                    "food_id": cls_by_id[cid]["food_id"],
                    "conf": round(score, 5),
                    "above_prod": score >= PROD_CONF,
                    "bbox_px": (x1, y1, x2, y2),
                    "bbox_norm": norm_box,
                    "grams": None,
                }
                if det["above_prod"]:
                    det["grams"] = adapter._crop_mass(image, det["bbox_px"])
                    prod_dets.append(det)
                raw_dets.append(det)
                raw_preds_by_class[cname].append((rid, score, norm_box))
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        # Also estimate mass directly on GT boxes for calorie decomposition (A-16)
        gtbox_grams = []
        for g in gt_items:
            gb = g["bbox"]
            px_box = (gb[0] * w, gb[1] * h, gb[2] * w, gb[3] * h)
            gtbox_grams.append(adapter._crop_mass(image, px_box))

        # Greedy Hungarian-like matching of prod_dets to gt_items by highest IoU (IoU >= 0.5)
        prod_dets.sort(key=lambda d: -d["conf"])
        matched_gt_for_det: dict[int, int] = {}
        matched_det_for_gt: dict[int, int] = {}
        pairs = []
        for di, d in enumerate(prod_dets):
            for gi, g in enumerate(gt_items):
                ov = iou_xyxy(d["bbox_norm"], g["bbox"])
                if ov >= 0.5:
                    # Prefer class-matching pairs when IoU is close
                    bonus = 0.05 if d["class_name"] == g["class_name"] else 0.0
                    pairs.append((ov + bonus, ov, di, gi))
        pairs.sort(reverse=True)
        for _score, _ov, di, gi in pairs:
            if di not in matched_gt_for_det and gi not in matched_det_for_gt:
                matched_gt_for_det[di] = gi
                matched_det_for_gt[gi] = di

        # Record all raw detections into A_results_instances.csv
        for idx, d in enumerate(raw_dets):
            best_g = None
            best_ov = 0.0
            for gi, g in enumerate(gt_items):
                ov = iou_xyxy(d["bbox_norm"], g["bbox"])
                if ov > best_ov:
                    best_ov = ov
                    best_g = g
            is_tp50 = bool(
                best_g and best_ov >= 0.5 and d["class_name"] == best_g["class_name"]
            )
            inst_rows.append(
                {
                    "row_id": rid,
                    "run_id": args.run_id,
                    "provider": "vietfood_local",
                    "det_idx": idx,
                    "class_name": d["class_name"],
                    "class_id": d["class_id"],
                    "conf": d["conf"],
                    "above_prod_thresh": d["above_prod"],
                    "bbox_xyxy_norm": ",".join(f"{v:.4f}" for v in d["bbox_norm"]),
                    "matched_gt_id": best_g["gt_id"]
                    if (best_g and best_ov >= 0.5)
                    else "",
                    "iou": round(best_ov, 4),
                    "tp_iou50": is_tp50,
                    "fp_iou50": not is_tp50,
                }
            )

        # Track per-class prod TP/FP/FN
        for di, d in enumerate(prod_dets):
            prod_counts_by_class[d["class_name"]]["pred"] += 1
            if di in matched_gt_for_det:
                gi = matched_gt_for_det[di]
                if d["class_name"] == gt_items[gi]["class_name"]:
                    prod_counts_by_class[d["class_name"]]["tp"] += 1
                else:
                    prod_counts_by_class[d["class_name"]]["fp"] += 1
                    prod_counts_by_class[gt_items[gi]["class_name"]]["fn"] += 1
                    confusion_counts[(gt_items[gi]["class_name"], d["class_name"])] += 1
            else:
                prod_counts_by_class[d["class_name"]]["fp"] += 1

        for gi, g in enumerate(gt_items):
            if gi not in matched_det_for_gt:
                prod_counts_by_class[g["class_name"]]["fn"] += 1
                confusion_counts[(g["class_name"], "<MISSED>")] += 1

        # Build per-dish output columns
        out_row: dict = {
            "row_id": rid,
            "benchmark_version": version,
            "run_id": args.run_id,
            "provider": "vietfood_local",
            "model_version": model_ver,
            "latency_ms": latency_ms,
            "status": "ok",
            "blocked_reason": "",
            "num_pred_dishes": len(prod_dets),
            "count_correct": len(prod_dets) == 2,
        }

        fp_cnt = 0
        fn_cnt = 0
        for di, d in enumerate(prod_dets):
            if (
                di not in matched_gt_for_det
                or d["class_name"] != gt_items[matched_gt_for_det[di]]["class_name"]
            ):
                fp_cnt += 1
        for gi, g in enumerate(gt_items):
            if (
                gi not in matched_det_for_gt
                or prod_dets[matched_det_for_gt[gi]]["class_name"] != g["class_name"]
            ):
                fn_cnt += 1
        out_row["fp_count"] = fp_cnt
        out_row["fn_count"] = fn_cnt
        out_row["extra_pred_detections"] = max(
            0, len(prod_dets) - len(matched_det_for_gt)
        )

        both_correct = True
        img_gt_kcal = 0.0
        img_pred_kcal = 0.0
        img_kcal_valid = True

        for gi, g in enumerate(gt_items):
            p = g["slot"]
            # Three distinct ranked proposals overlapping the GT at IoU >= 0.5.
            ov_cands = []
            for rd in raw_dets:
                ov = iou_xyxy(rd["bbox_norm"], g["bbox"])
                if ov >= 0.5:
                    ov_cands.append((rd["conf"], rd["class_name"]))
            ov_cands.sort(reverse=True)
            top3 = []
            for _sc, cn in ov_cands:
                if cn not in top3:
                    top3.append(cn)
                if len(top3) == 3:
                    break
            top3_ok = g["class_name"] in top3

            gtbox_g = round(gtbox_grams[gi], 2) if gtbox_grams[gi] is not None else ""
            out_row[f"{p}_gtbox_pred_portion_g"] = gtbox_g

            if gi in matched_det_for_gt:
                d = prod_dets[matched_det_for_gt[gi]]
                ov = iou_xyxy(d["bbox_norm"], g["bbox"])
                top1_ok = d["class_name"] == g["class_name"]
                pred_g = round(d["grams"], 2) if d["grams"] is not None else None
                pred_al = set(cls_meta[d["class_name"]]["allergens"])
                # Allergen miss: GT has allergens that predicted class does NOT cover
                al_miss = bool(g["allergens"] - pred_al) if g["is_ac"] else False
                pred_kcal_100 = cls_meta[d["class_name"]]["kcal_per_100g"]
                pred_kcal = (
                    round(pred_kcal_100 * pred_g / 100.0, 2)
                    if (pred_kcal_100 is not None and pred_g is not None)
                    else None
                )

                out_row[f"{p}_pred_class"] = d["class_name"]
                out_row[f"{p}_pred_food_id"] = d["food_id"]
                out_row[f"{p}_top1_conf"] = d["conf"]
                out_row[f"{p}_top3_classes"] = "|".join(top3)
                out_row[f"{p}_bbox_pred"] = ",".join(f"{v:.4f}" for v in d["bbox_norm"])
                out_row[f"{p}_iou"] = round(ov, 4)
                out_row[f"{p}_top1_correct"] = top1_ok
                out_row[f"{p}_top3_correct"] = top3_ok
                out_row[f"{p}_pred_portion_g"] = pred_g if pred_g is not None else ""
                out_row[f"{p}_pred_allergens"] = "|".join(sorted(pred_al))
                out_row[f"{p}_allergen_miss"] = al_miss
                out_row[f"{p}_conf_bin"] = conf_bin(d["conf"])
                out_row[f"{p}_portion_over_2_5x_default"] = bool(
                    pred_g is not None
                    and g["default_g"] > 0
                    and pred_g > 2.5 * g["default_g"]
                )

                if g["gt_g"] and pred_g is not None:
                    err_g = round(pred_g - g["gt_g"], 2)
                    out_row[f"{p}_portion_err_g"] = err_g
                    out_row[f"{p}_portion_abs_pct_err"] = round(
                        abs(err_g) / g["gt_g"] * 100.0, 2
                    )
                else:
                    out_row[f"{p}_portion_err_g"] = ""
                    out_row[f"{p}_portion_abs_pct_err"] = ""

                out_row[f"{p}_pred_kcal"] = pred_kcal if pred_kcal is not None else ""
                if g["gt_kcal"] and g["gt_kcal"] > 0 and pred_kcal is not None:
                    out_row[f"{p}_kcal_abs_pct_err"] = round(
                        abs(pred_kcal - g["gt_kcal"]) / g["gt_kcal"] * 100.0, 2
                    )
                    # A-16 Decomposition:
                    kb_only = (
                        (g["kcal_100"] * g["gt_g"] / 100.0)
                        if (g["kcal_100"] and g["gt_g"])
                        else g["gt_kcal"]
                    )
                    out_row[f"{p}_kcal_err_kb_only_pct"] = round(
                        abs(kb_only - g["gt_kcal"]) / g["gt_kcal"] * 100.0, 2
                    )
                    portion_only = (
                        (g["kcal_100"] * gtbox_grams[gi] / 100.0)
                        if (g["kcal_100"] and gtbox_grams[gi])
                        else None
                    )
                    out_row[f"{p}_kcal_err_portion_only_pct"] = (
                        round(
                            abs(portion_only - g["gt_kcal"]) / g["gt_kcal"] * 100.0, 2
                        )
                        if portion_only is not None
                        else ""
                    )
                    recog_only = (
                        (pred_kcal_100 * g["gt_g"] / 100.0)
                        if (pred_kcal_100 is not None and g["gt_g"])
                        else None
                    )
                    out_row[f"{p}_kcal_err_recog_only_pct"] = (
                        round(abs(recog_only - g["gt_kcal"]) / g["gt_kcal"] * 100.0, 2)
                        if recog_only is not None
                        else ""
                    )
                    img_gt_kcal += g["gt_kcal"]
                    img_pred_kcal += pred_kcal
                else:
                    out_row[f"{p}_kcal_abs_pct_err"] = ""
                    out_row[f"{p}_kcal_err_kb_only_pct"] = ""
                    out_row[f"{p}_kcal_err_portion_only_pct"] = ""
                    out_row[f"{p}_kcal_err_recog_only_pct"] = ""
                    img_kcal_valid = False

                if not top1_ok:
                    both_correct = False
            else:
                both_correct = False
                al_miss = g["is_ac"]
                out_row[f"{p}_pred_class"] = ""
                out_row[f"{p}_pred_food_id"] = ""
                out_row[f"{p}_top1_conf"] = ""
                out_row[f"{p}_top3_classes"] = "|".join(top3)
                out_row[f"{p}_bbox_pred"] = ""
                out_row[f"{p}_iou"] = 0.0
                out_row[f"{p}_top1_correct"] = False
                out_row[f"{p}_top3_correct"] = top3_ok
                out_row[f"{p}_pred_portion_g"] = ""
                out_row[f"{p}_portion_err_g"] = ""
                out_row[f"{p}_portion_abs_pct_err"] = ""
                out_row[f"{p}_portion_over_2_5x_default"] = False
                out_row[f"{p}_pred_kcal"] = ""
                out_row[f"{p}_kcal_abs_pct_err"] = ""
                out_row[f"{p}_kcal_err_kb_only_pct"] = 0.0 if g["gt_kcal"] else ""
                portion_only = (
                    (g["kcal_100"] * gtbox_grams[gi] / 100.0)
                    if (g["kcal_100"] and gtbox_grams[gi] and g["gt_kcal"])
                    else None
                )
                out_row[f"{p}_kcal_err_portion_only_pct"] = (
                    round(abs(portion_only - g["gt_kcal"]) / g["gt_kcal"] * 100.0, 2)
                    if portion_only is not None
                    else ""
                )
                out_row[f"{p}_kcal_err_recog_only_pct"] = 100.0 if g["gt_kcal"] else ""
                out_row[f"{p}_pred_allergens"] = ""
                out_row[f"{p}_allergen_miss"] = al_miss
                out_row[f"{p}_conf_bin"] = "none"
                if g["gt_kcal"]:
                    img_gt_kcal += g["gt_kcal"]
                    img_kcal_valid = False

        out_row["pair_exact_match"] = both_correct
        out_row["img_gt_kcal"] = round(img_gt_kcal, 2) if img_gt_kcal > 0 else ""
        out_row["img_pred_kcal"] = round(img_pred_kcal, 2) if img_kcal_valid else ""
        out_row["img_kcal_abs_pct_err"] = (
            round(abs(img_pred_kcal - img_gt_kcal) / img_gt_kcal * 100.0, 2)
            if (img_kcal_valid and img_gt_kcal > 0)
            else ""
        )
        res_rows.append(out_row)

    # Record honest blocked rows for VLM providers (A-19) without fabricating numbers
    for prov, reason in (
        ("gemini_vlm", "Gemini VLM is outside this local-provider run"),
        ("deepseek_vlm", "DeepSeek VLM is outside this local-provider run"),
    ):
        blk = {k: "" for k in A_RESULT_FIELDS}
        if any(r["provider"] == prov for r in earlier):
            continue
        blk["row_id"] = f"PROVIDER_{prov}"
        blk["benchmark_version"] = version
        blk["run_id"] = args.run_id
        blk["provider"] = prov
        blk["model_version"] = prov
        blk["status"] = "blocked"
        blk["blocked_reason"] = reason
        res_rows.append(blk)

    # Compute per-class AP table across ALL 57 supported classes (A-01, A-02, A-03)
    ap_rows: list[dict] = []
    iou_thresholds = [round(0.5 + 0.05 * k, 2) for k in range(10)]
    for cid in sorted(cls_by_id):
        meta = cls_by_id[cid]
        cname = meta["class_name"]
        gt_map = gt_boxes_by_class.get(cname, {})
        n_gt = sum(len(v) for v in gt_map.values())
        preds = raw_preds_by_class.get(cname, [])
        pc = prod_counts_by_class[cname]
        if n_gt > 0:
            ap50 = compute_ap_for_class(gt_map, preds, 0.5)
            aps = [compute_ap_for_class(gt_map, preds, thr) for thr in iou_thresholds]
            ap50_95 = round(
                sum(a for a in aps if a is not None) / len(iou_thresholds), 6
            )
            prec = (
                round(pc["tp"] / max(1, pc["tp"] + pc["fp"]), 4)
                if (pc["tp"] + pc["fp"]) > 0
                else 0.0
            )
            rec = round(pc["tp"] / n_gt, 4)
            st = "ok"
        else:
            ap50 = ""
            ap50_95 = ""
            prec = ""
            rec = ""
            st = "no_samples"
        min_req = 8 if meta["is_allergen_critical"] else 3
        ap_rows.append(
            {
                "run_id": args.run_id,
                "class_id": cid,
                "class_name": cname,
                "food_id": meta["food_id"],
                "gt_instances": n_gt,
                "pred_instances_prod": pc["pred"],
                "tp_prod": pc["tp"],
                "fp_prod": pc["fp"],
                "fn_prod": pc["fn"],
                "precision_prod": prec,
                "recall_prod": rec,
                "ap50": ap50,
                "ap50_95": ap50_95,
                "is_allergen_critical": meta["is_allergen_critical"],
                "low_sample": n_gt < min_req,
                "status": st,
            }
        )

    # Top-10 confusion pairs (A-10)
    conf_rows: list[dict] = []
    for rank, ((gt_c, pred_c), cnt) in enumerate(
        confusion_counts.most_common(10), start=1
    ):
        gt_tot = max(1, gt_class_totals[gt_c])
        gt_al = set(cls_meta.get(gt_c, {}).get("allergens") or ())
        pr_al = (
            set(cls_meta.get(pred_c, {}).get("allergens") or ())
            if pred_c != "<MISSED>"
            else set()
        )
        conf_rows.append(
            {
                "run_id": args.run_id,
                "rank": rank,
                "gt_class": gt_c,
                "pred_class": pred_c,
                "count": cnt,
                "pct_of_gt_class": round(cnt / gt_tot * 100.0, 2),
                "allergen_risk": bool(gt_al - pr_al),
            }
        )

    prior_detections = [
        r
        for r in read_csv(RES_INST_PATH)
        if r["run_id"] != args.run_id or r["row_id"] in done_ids
    ]
    write_csv(RES_INST_PATH, A_INST_FIELDS, [*prior_detections, *inst_rows])
    append_csv(RES_PATH, A_RESULT_FIELDS, res_rows)
    for path, fields, rows in (
        (CLASS_AP_PATH, A_CLASS_AP_FIELDS, ap_rows),
        (CONF_TOP10_PATH, A_CONF_FIELDS, conf_rows),
    ):
        previous = [r for r in read_csv(path) if r["run_id"] != args.run_id]
        write_csv(path, fields, [*previous, *rows])

    finished = utc_now_iso()
    valid_aps = [r["ap50"] for r in ap_rows if isinstance(r["ap50"], float)]
    map50 = round(sum(valid_aps) / len(valid_aps) * 100.0, 2) if valid_aps else 0.0
    local_rows = [r for r in res_rows if r["provider"] == "vietfood_local"]
    log_run(
        run_id=args.run_id,
        benchmark="A",
        benchmark_version=version,
        started_at=started,
        finished_at=finished,
        model_info=model_ver,
        provider="vietfood_local",
        seed=args.seed,
        n_rows=len(local_rows),
        status="ok",
        notes=f"mAP50={map50}% classes_present={len(valid_aps)}/57 vlm_blocked=2",
    )
    print(
        f"Benchmark A complete (run_id={args.run_id}): {len(local_rows)} images, mAP@0.5={map50}% ({len(valid_aps)} classes present)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
