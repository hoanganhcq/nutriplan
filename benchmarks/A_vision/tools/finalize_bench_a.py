"""Merge curated Benchmark A batches into frozen v1 golden CSVs, YOLO labels, manifest,
ATTRIBUTION.md, A_class_coverage.csv, and A_weighing_protocol.{csv,md}.

NEVER alters golden labels after evaluation; strictly enforces:
  - exact 2 dishes per image
  - both classes in the 57 supported classes
  - valid normalized bboxes (0 <= x1 < x2 <= 1, 0 <= y1 < y2 <= 1)
  - zero duplicate images (SHA-256 + dHash)
  - honest portion_gt_source = reference_estimate (never falsely marked weighed!)
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import re
import shutil
import sys
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BENCH_ROOT.parent
sys.path.insert(0, str(BENCH_ROOT))

from common.csv_utils import (
    read_csv,
    record_freeze,
    require_unfrozen,
    sha256_file,
    utc_now_iso,
    write_csv,
)
from A_vision.tools.harvest_candidates_v3 import compute_dhash
from PIL import Image, ImageOps

A_DIR = BENCH_ROOT / "A_vision"
TOOLS_DIR = A_DIR / "tools"
IMG_OUT_DIR = A_DIR / "images"
YOLO_DIR = A_DIR / "labels_yolo"

SOUP_CLASSES = {
    "Banh canh",
    "Bo kho",
    "Bun bo Hue",
    "Bun cha",
    "Bun mam",
    "Bun rieu",
    "Canh",
    "Hu tieu",
    "Kho qua thit",
    "Lau",
    "Pho",
    "Cao lau",
    "Mi Quang",
    "Bun cha ca",
    "Chao long",
    "Sup cua",
}

GOLDEN_FIELDS = [
    "row_id",
    "benchmark_version",
    "image_file",
    "num_dishes",
    "pair_type",
    "layout",
    "lighting",
    "view_angle",
    "object_size",
    "source",
    "image_sha256",
    "phash",
    "leakage_check",
    "label_verified_by",
    "human_spot_check",
    "low_sample",
    "notes",
    # Dish 1
    "d1_food_id",
    "d1_food_name_vi",
    "d1_class_name",
    "d1_bbox_xyxy_norm",
    "d1_bbox_source",
    "d1_is_allergen_critical",
    "d1_allergens",
    "d1_portion_group",
    "d1_default_portion_g",
    "d1_gt_portion_g",
    "d1_portion_gt_source",
    "d1_gt_kcal",
    "d1_gt_protein_g",
    "d1_gt_fat_g",
    "d1_gt_carb_g",
    "d1_gt_sodium_mg",
    # Dish 2
    "d2_food_id",
    "d2_food_name_vi",
    "d2_class_name",
    "d2_bbox_xyxy_norm",
    "d2_bbox_source",
    "d2_is_allergen_critical",
    "d2_allergens",
    "d2_portion_group",
    "d2_default_portion_g",
    "d2_gt_portion_g",
    "d2_portion_gt_source",
    "d2_gt_kcal",
    "d2_gt_protein_g",
    "d2_gt_fat_g",
    "d2_gt_carb_g",
    "d2_gt_sodium_mg",
]

INST_FIELDS = [
    "row_id",
    "instance_idx",
    "benchmark_version",
    "image_file",
    "food_id",
    "food_name_vi",
    "class_id",
    "class_name",
    "bbox_xyxy_norm",
    "bbox_source",
    "is_allergen_critical",
    "allergens",
    "portion_group",
    "default_portion_g",
    "gt_portion_g",
    "portion_gt_source",
    "gt_kcal",
    "gt_protein_g",
    "gt_fat_g",
    "gt_carb_g",
    "gt_sodium_mg",
]


def load_kb():
    cfg = json.loads(
        (REPO_ROOT / "ai/models/vietfood/config.json").read_text(encoding="utf-8")
    )
    mp = json.loads(
        (REPO_ROOT / "data/knowledge_base/vietfood/data/model_mapping.json").read_text(
            encoding="utf-8"
        )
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

    # Load default_portion_g from vietfood foods/attributes or nutrition fallback
    port_by_fid: dict[str, float] = {}
    attrs_path = REPO_ROOT / "data/knowledge_base/vietfood/data/food_attributes.json"
    if attrs_path.is_file():
        attrs = json.loads(attrs_path.read_text(encoding="utf-8"))
        entries = attrs.get("foods", attrs) if isinstance(attrs, dict) else attrs
        if isinstance(entries, dict):
            for fid, info in entries.items():
                if isinstance(info, dict) and info.get("default_portion_g"):
                    port_by_fid[fid] = float(info["default_portion_g"])
        elif isinstance(entries, list):
            for info in entries:
                if (
                    isinstance(info, dict)
                    and info.get("food_id")
                    and info.get("default_portion_g")
                ):
                    port_by_fid[info["food_id"]] = float(info["default_portion_g"])

    cls_map: dict[str, dict] = {}
    for e in sorted(mp["entries"], key=lambda x: x["dataset_class_id"]):
        cid = e["dataset_class_id"]
        if cid not in sup_ids or not e.get("supported_output"):
            continue
        cands = e.get("candidate_food_ids") or []
        fid = cands[0] if cands else ""
        al_set: set[str] = set()
        for cf in cands:
            al_set |= al_by_fid.get(cf, set())
        nut = nut_by_fid.get(fid, {})
        pg = "soup" if e["model_label"] in SOUP_CLASSES else "dry"
        default_g = port_by_fid.get(fid)
        if not default_g and (serving := nut.get("serving_grams")):
            default_g = float(serving) if float(serving) > 0 else None
        cls_map[e["model_label"]] = {
            "class_id": cid,
            "class_name": e["model_label"],
            "food_id": fid,
            "food_name_vi": nut.get("name_vi") or e.get("name_vi") or e["model_label"],
            "allergens": sorted(al_set),
            "is_allergen_critical": len(al_set) > 0,
            "portion_group": pg,
            "default_portion_g": round(default_g, 1) if default_g else None,
            "nut": nut,
        }
    return cls_map


def clamp_bbox(b: list[float]) -> list[float] | None:
    if not isinstance(b, list) or len(b) != 4:
        return None
    x1, y1, x2, y2 = map(float, b)
    if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
        return None
    return [round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4)]


def calc_nut(nut: dict, col: str, grams: float | None) -> str | float:
    if col == "kcal":
        col = "energy_kcal"
    if grams is None or col in nut.get("missing_nutrients", "").split("|"):
        return ""
    raw = nut.get(col)
    if raw is None or str(raw).strip() == "":
        return ""
    try:
        return round(float(raw) * grams / float(nut.get("basis_g") or 100), 2)
    except (ValueError, ZeroDivisionError):
        return ""


def pair_type(pg1: str, pg2: str) -> str:
    s = sorted([pg1, pg2])
    if s == ["dry", "dry"]:
        return "dry+dry"
    if s == ["soup", "soup"]:
        return "soup+soup"
    return "dry+soup"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pilot", action="store_true", help="Freeze an explicitly undersized pilot"
    )
    args = parser.parse_args()
    require_unfrozen("A_vision")
    cls_map = load_kb()
    manifest_raw = read_csv(A_DIR / "candidates_manifest.csv")
    cand_by_id = {r["cand_id"]: r for r in manifest_raw}

    accepted_map: dict[str, dict] = {}
    rejected_map: dict[str, str] = {}

    for jf in sorted(TOOLS_DIR.glob("curation_labels_*.json")):
        data = json.loads(jf.read_text(encoding="utf-8"))
        for item in data.get("accepted") or []:
            cid = item.get("cand_id") or item.get("id")
            if not cid or cid in accepted_map:
                continue
            if "dishes" in item and len(item["dishes"]) == 2:
                d1_c, d1_b = item["dishes"][0]["class"], item["dishes"][0]["bbox"]
                d2_c, d2_b = item["dishes"][1]["class"], item["dishes"][1]["bbox"]
            else:
                d1_c, d1_b = item.get("d1_class"), item.get("d1_bbox")
                d2_c, d2_b = item.get("d2_class"), item.get("d2_bbox")
            b1 = clamp_bbox(d1_b)
            b2 = clamp_bbox(d2_b)
            if d1_c not in cls_map or d2_c not in cls_map or not b1 or not b2:
                rejected_map[cid] = "invalid_class_or_bbox"
                continue
            if (
                cid not in cand_by_id
                or not (A_DIR / cand_by_id[cid]["image_file"]).is_file()
            ):
                continue
            accepted_map[cid] = {
                "cand_id": cid,
                "d1_class": d1_c,
                "d1_bbox": b1,
                "d2_class": d2_c,
                "d2_bbox": b2,
                "layout": item.get("layout")
                if item.get("layout") in ("separate_plates", "same_tray")
                else "separate_plates",
                "lighting": item.get("lighting")
                if item.get("lighting") in ("normal", "low", "angled")
                else "normal",
                "view_angle": item.get("view_angle")
                if item.get("view_angle") in ("top_down", "angled")
                else "angled",
                "notes": item.get("notes", ""),
            }
        for item in data.get("rejected") or []:
            cid = item.get("cand_id") or item.get("id")
            reason = (
                item.get("reject_reason") or item.get("reason") or "rejected_manual"
            )
            if cid and cid not in accepted_map:
                rejected_map[cid] = reason
        for cid, reason in (data.get("review_exclusions") or {}).items():
            accepted_map.pop(cid, None)
            rejected_map[cid] = reason

    # Compare with public project samples and the local learning photo folders.
    # The original YOLO11m and Nutrition5k splits are not in this checkout.
    known_hashes = set()
    known_pixels = []
    for folder in (
        REPO_ROOT / "data/FE_images",
        REPO_ROOT / "data/continuous_learning",
    ):
        for path in folder.rglob("*"):
            if (
                path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
                and path.is_file()
            ):
                try:
                    with Image.open(path) as image:
                        known_pixels.append(
                            int(compute_dhash(ImageOps.exif_transpose(image)), 16)
                        )
                    known_hashes.add(sha256_file(path))
                except OSError:
                    continue
    hashes = set()
    perceptual = []
    for cid in list(accepted_map):
        cand = cand_by_id[cid]
        source = (A_DIR / cand["image_file"]).resolve()
        license_url = cand["license_url"]
        if not (
            source.is_relative_to((A_DIR / "candidates_raw").resolve())
            and cand["source_url"]
            and cand["page_url"]
            and cand["author"]
            and re.fullmatch(
                r"https?://creativecommons\.org/(?:licenses/by(?:-sa)?/[0-9.]+"
                r"(?:/[a-z-]+)?|publicdomain/(?:zero|mark)/1\.0)(?:/deed\.[\w-]+)?/?",
                license_url,
            )
        ):
            reason = "unverified_reuse_attribution"
        else:
            digest = sha256_file(source)
            with Image.open(source) as photo:
                photo = ImageOps.exif_transpose(photo)
                short_edge = min(photo.size)
                ph = int(compute_dhash(photo), 16)
            if short_edge < 320:
                reason = "short_edge_below_320px"
            elif digest != cand["sha256"] or ph != int(cand["phash"], 16):
                reason = "candidate_hash_mismatch"
            elif digest in known_hashes or any(
                (ph ^ h).bit_count() <= 6 for h in known_pixels
            ):
                reason = "near_duplicate_local_project_or_learning"
            elif digest in hashes or any((ph ^ h).bit_count() <= 6 for h in perceptual):
                reason = "near_duplicate_golden"
            else:
                hashes.add(digest)
                perceptual.append(ph)
                continue
        rejected_map[cid] = reason
        del accepted_map[cid]

    # Cap to target 150-160 if we have more than 160 (prefer rare classes first!)
    selected_ids = list(accepted_map.keys())
    if len(selected_ids) > 160:
        cls_freq = collections.Counter()
        for cid in selected_ids:
            cls_freq[accepted_map[cid]["d1_class"]] += 1
            cls_freq[accepted_map[cid]["d2_class"]] += 1
        # Sort by rarity of the rarer dish in the pair
        selected_ids.sort(
            key=lambda cid: (
                min(
                    cls_freq[accepted_map[cid]["d1_class"]],
                    cls_freq[accepted_map[cid]["d2_class"]],
                ),
                cid,
            )
        )
        overflow = selected_ids[160:]
        selected_ids = selected_ids[:160]
        for cid in overflow:
            rejected_map[cid] = "over_target_160_cap"
    selected_set = set(selected_ids)
    if not selected_ids:
        parser.error("No verified, eligible images to freeze")
    if len(selected_ids) < 140 and not args.pilot:
        parser.error(f"{len(selected_ids)} eligible images. The v1 minimum is 140.")
    version = "pilot-v1" if args.pilot else "v1"

    for directory in (IMG_OUT_DIR, YOLO_DIR):
        if directory.exists() and any(directory.iterdir()):
            parser.error(
                f"Existing {directory.name} output must be archived before freezing"
            )
    IMG_OUT_DIR.mkdir(parents=True, exist_ok=True)
    YOLO_DIR.mkdir(parents=True, exist_ok=True)

    # First pass count class occurrences in selected set to mark low_sample accurately
    sel_cls_counts = collections.Counter()
    for cid in selected_ids:
        sel_cls_counts[accepted_map[cid]["d1_class"]] += 1
        sel_cls_counts[accepted_map[cid]["d2_class"]] += 1

    golden_rows: list[dict] = []
    inst_rows: list[dict] = []
    manifest_rows: list[dict] = []
    attributions: list[dict] = []

    cand_to_rowid: dict[str, str] = {}
    for idx, cid in enumerate(sorted(selected_ids), start=1):
        rid = f"A-{idx:03d}"
        cand_to_rowid[cid] = rid
        acc = accepted_map[cid]
        cand = cand_by_id[cid]
        src_img = A_DIR / cand["image_file"]
        dst_rel = f"images/{rid}.jpg"
        dst_img = A_DIR / dst_rel
        shutil.copy2(src_img, dst_img)
        img_sha = sha256_file(dst_img)

        m1 = cls_map[acc["d1_class"]]
        m2 = cls_map[acc["d2_class"]]
        g1 = m1["default_portion_g"]
        g2 = m2["default_portion_g"]
        min1 = 8 if m1["is_allergen_critical"] else 3
        min2 = 8 if m2["is_allergen_critical"] else 3
        is_low = (sel_cls_counts[m1["class_name"]] < min1) or (
            sel_cls_counts[m2["class_name"]] < min2
        )
        areas = [
            (b[2] - b[0]) * (b[3] - b[1]) for b in (acc["d1_bbox"], acc["d2_bbox"])
        ]

        grow = {
            "row_id": rid,
            "benchmark_version": version,
            "image_file": dst_rel,
            "num_dishes": 2,
            "pair_type": pair_type(m1["portion_group"], m2["portion_group"]),
            "layout": acc["layout"],
            "lighting": acc["lighting"],
            "view_angle": acc["view_angle"],
            "object_size": "small" if min(areas) < 0.10 else "large",
            "source": cand["source"],
            "image_sha256": img_sha,
            "phash": cand["phash"],
            "leakage_check": "not_possible",
            "label_verified_by": "agent",
            "human_spot_check": "",
            "low_sample": is_low,
            "notes": f"{cid} · không trùng ảnh repo/học cục bộ · {acc['notes']}".strip(),
        }
        yolo_lines: list[str] = []
        for slot_i, (slot_p, meta, bbox, grams) in enumerate(
            (("d1", m1, acc["d1_bbox"], g1), ("d2", m2, acc["d2_bbox"], g2)), start=1
        ):
            nut = meta["nut"]
            grow[f"{slot_p}_food_id"] = meta["food_id"]
            grow[f"{slot_p}_food_name_vi"] = meta["food_name_vi"]
            grow[f"{slot_p}_class_name"] = meta["class_name"]
            grow[f"{slot_p}_bbox_xyxy_norm"] = ",".join(f"{v:.4f}" for v in bbox)
            grow[f"{slot_p}_bbox_source"] = "agent_manual"
            grow[f"{slot_p}_is_allergen_critical"] = meta["is_allergen_critical"]
            grow[f"{slot_p}_allergens"] = "|".join(meta["allergens"])
            grow[f"{slot_p}_portion_group"] = meta["portion_group"]
            grow[f"{slot_p}_default_portion_g"] = grams
            grow[f"{slot_p}_gt_portion_g"] = grams
            portion_source = "reference_estimate" if grams is not None else "none"
            grow[f"{slot_p}_portion_gt_source"] = portion_source
            grow[f"{slot_p}_gt_kcal"] = calc_nut(nut, "kcal", grams)
            grow[f"{slot_p}_gt_protein_g"] = calc_nut(nut, "protein_g", grams)
            grow[f"{slot_p}_gt_fat_g"] = calc_nut(nut, "fat_g", grams)
            grow[f"{slot_p}_gt_carb_g"] = calc_nut(nut, "carb_g", grams)
            grow[f"{slot_p}_gt_sodium_mg"] = calc_nut(nut, "sodium_mg", grams)

            inst_rows.append(
                {
                    "row_id": rid,
                    "instance_idx": slot_i,
                    "benchmark_version": version,
                    "image_file": dst_rel,
                    "food_id": meta["food_id"],
                    "food_name_vi": meta["food_name_vi"],
                    "class_id": meta["class_id"],
                    "class_name": meta["class_name"],
                    "bbox_xyxy_norm": grow[f"{slot_p}_bbox_xyxy_norm"],
                    "bbox_source": "agent_manual",
                    "is_allergen_critical": meta["is_allergen_critical"],
                    "allergens": grow[f"{slot_p}_allergens"],
                    "portion_group": meta["portion_group"],
                    "default_portion_g": grams,
                    "gt_portion_g": grams,
                    "portion_gt_source": portion_source,
                    "gt_kcal": grow[f"{slot_p}_gt_kcal"],
                    "gt_protein_g": grow[f"{slot_p}_gt_protein_g"],
                    "gt_fat_g": grow[f"{slot_p}_gt_fat_g"],
                    "gt_carb_g": grow[f"{slot_p}_gt_carb_g"],
                    "gt_sodium_mg": grow[f"{slot_p}_gt_sodium_mg"],
                }
            )
            cx = (bbox[0] + bbox[2]) / 2.0
            cy = (bbox[1] + bbox[3]) / 2.0
            bw = bbox[2] - bbox[0]
            bh = bbox[3] - bbox[1]
            yolo_lines.append(f"{meta['class_id']} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")

        (YOLO_DIR / f"{rid}.txt").write_text(
            "\n".join(yolo_lines) + "\n", encoding="utf-8"
        )
        golden_rows.append(grow)
        attributions.append(
            {
                "row_id": rid,
                "file": dst_rel,
                "author": cand["author"],
                "license": cand["license"],
                "license_url": cand["license_url"],
                "page_url": cand["page_url"],
                "source_url": cand["source_url"],
            }
        )

    # Build full A_image_manifest.csv preserving BOTH accepted AND rejected rows
    manifest_fields = [
        "row_id",
        "cand_id",
        "image_file",
        "source",
        "source_url",
        "page_url",
        "author",
        "license",
        "license_url",
        "retrieved_at",
        "width_px",
        "height_px",
        "file_size_kb",
        "sha256",
        "phash",
        "status",
        "reject_reason",
    ]
    for r in manifest_raw:
        cid = r["cand_id"]
        if cid in selected_set:
            rid = cand_to_rowid[cid]
            manifest_rows.append(
                {
                    "row_id": rid,
                    "cand_id": cid,
                    "image_file": f"images/{rid}.jpg",
                    "source": r["source"],
                    "source_url": r["source_url"],
                    "page_url": r["page_url"],
                    "author": r["author"],
                    "license": r["license"],
                    "license_url": r["license_url"],
                    "retrieved_at": r["retrieved_at"],
                    "width_px": r["width_px"],
                    "height_px": r["height_px"],
                    "file_size_kb": r["file_size_kb"],
                    "sha256": r["sha256"],
                    "phash": r["phash"],
                    "status": "accepted",
                    "reject_reason": "",
                }
            )
        else:
            rr = r.get("reject_reason") or rejected_map.get(cid)
            manifest_rows.append(
                {
                    "row_id": cid,
                    "cand_id": cid,
                    "image_file": r.get("image_file", ""),
                    "source": r["source"],
                    "source_url": r["source_url"],
                    "page_url": r["page_url"],
                    "author": r["author"],
                    "license": r["license"],
                    "license_url": r["license_url"],
                    "retrieved_at": r["retrieved_at"],
                    "width_px": r["width_px"],
                    "height_px": r["height_px"],
                    "file_size_kb": r["file_size_kb"],
                    "sha256": r["sha256"],
                    "phash": r["phash"],
                    "status": "rejected" if rr else "pending_review",
                    "reject_reason": rr or "",
                }
            )

    # Build A_class_coverage.csv for all 57 classes
    cov_fields = [
        "class_id",
        "class_name",
        "food_id",
        "food_name_vi",
        "is_allergen_critical",
        "allergens",
        "required_min",
        "actual_count",
        "gap_needed",
        "low_sample",
    ]
    cov_rows = []
    for cname, m in sorted(cls_map.items(), key=lambda kv: kv[1]["class_id"]):
        req = 8 if m["is_allergen_critical"] else 3
        act = sel_cls_counts.get(cname, 0)
        cov_rows.append(
            {
                "class_id": m["class_id"],
                "class_name": cname,
                "food_id": m["food_id"],
                "food_name_vi": m["food_name_vi"],
                "is_allergen_critical": m["is_allergen_critical"],
                "allergens": "|".join(m["allergens"]),
                "required_min": req,
                "actual_count": act,
                "gap_needed": max(0, req - act),
                "low_sample": act < req,
            }
        )

    # Build A_weighing_protocol.csv (40 stratified dishes with BLANK weighed_g for user weighing)
    weigh_fields = [
        "protocol_id",
        "class_name",
        "food_id",
        "food_name_vi",
        "portion_group",
        "is_allergen_critical",
        "kb_default_portion_g",
        "pair_suggestion",
        "reference_object_required",
        "weighed_g",
        "dish_photo_filename",
        "weighing_date",
        "scale_model",
        "notes",
    ]
    weigh_rows = []
    # Pick 40 priority dishes (20 dry, 20 soup / allergen-critical mix)
    soup_c = [m for m in cls_map.values() if m["portion_group"] == "soup"]
    dry_c = [m for m in cls_map.values() if m["portion_group"] == "dry"]
    picked = (
        sorted(soup_c, key=lambda x: (-int(x["is_allergen_critical"]), x["class_id"]))[
            :16
        ]
        + sorted(dry_c, key=lambda x: (-int(x["is_allergen_critical"]), x["class_id"]))[
            :24
        ]
    )
    for i, m in enumerate(picked, start=1):
        pair_hint = (
            "Cơm trắng (Com)"
            if m["portion_group"] == "dry" and m["class_name"] != "Com"
            else "Rau sống (Rau) hoặc Bánh mì (Banh mi)"
        )
        weigh_rows.append(
            {
                "protocol_id": f"W-{i:02d}",
                "class_name": m["class_name"],
                "food_id": m["food_id"],
                "food_name_vi": m["food_name_vi"],
                "portion_group": m["portion_group"],
                "is_allergen_critical": m["is_allergen_critical"],
                "kb_default_portion_g": m["default_portion_g"],
                "pair_suggestion": pair_hint,
                "reference_object_required": "Đũa / thìa chuẩn 18cm hoặc bát ăn cơm đường kính 11.5cm",
                "weighed_g": "",
                "dish_photo_filename": "",
                "weighing_date": "",
                "scale_model": "",
                "notes": "Điền khối lượng cân thực tế (gram, không tính bát/đĩa); agent không tự điền",
            }
        )

    write_csv(A_DIR / "A_golden.csv", GOLDEN_FIELDS, golden_rows)
    write_csv(A_DIR / "A_instances_gt.csv", INST_FIELDS, inst_rows)
    write_csv(A_DIR / "A_image_manifest.csv", manifest_fields, manifest_rows)
    write_csv(A_DIR / "A_class_coverage.csv", cov_fields, cov_rows)
    write_csv(A_DIR / "A_weighing_protocol.csv", weigh_fields, weigh_rows)

    # Write ATTRIBUTION.md
    md_lines = [
        "# Benchmark A – Image Licensing & Attribution",
        "",
        f"Generated: `{utc_now_iso()}` — Total accepted 2-dish images: **{len(attributions)}**.",
        "All images use reusable licenses (CC0 / Public Domain / CC-BY / CC-BY-SA) from Wikimedia Commons or Openverse.",
        "",
        "| Row ID | File | Author | License | Source Page |",
        "|---|---|---|---|---|",
    ]
    for a in attributions:
        auth = str(a["author"]).replace("|", "/").replace("\n", " ")[:60]
        lic = (
            f"[{a['license']}]({a['license_url']})"
            if a["license_url"]
            else a["license"]
        )
        page = f"[link]({a['page_url']})" if a["page_url"] else a["source_url"]
        md_lines.append(f"| {a['row_id']} | `{a['file']}` | {auth} | {lic} | {page} |")
    (A_DIR / "ATTRIBUTION.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    # Write A_weighing_protocol.md
    wmd = [
        "# Quy trình cân thật khẩu phần (Benchmark A – Ground Truth `weighed`)",
        "",
        "Để đánh giá chính thức chỉ số **A-12 (Portion MAE)** và **A-15 (Kcal MAE % – mục tiêu T2 ≤ 15–20%)**,",
        "hệ thống yêu cầu ground truth **đã cân thật** (`portion_gt_source = weighed`), không dùng ước lượng mặc định.",
        "",
        "## Các bước thực hiện (40 phần món đề xuất trong `A_weighing_protocol.csv`)",
        "1. Đặt bát/đĩa rỗng lên cân bếp điện tử (độ chia 1 g), nhấn **TARE** về `0 g`.",
        "2. Cho món ăn vào bát/đĩa và ghi **khối lượng ròng (g)** vào cột `weighed_g` (với món nước: cân tổng phần ăn gồm cái + nước dùng thường ăn).",
        "3. Đặt **2 món thuộc 57 lớp** cùng nhau trên bàn, kèm **vật tham chiếu** (đũa/thìa 18 cm hoặc bát ăn cơm 11.5 cm).",
        "4. Chụp ảnh bằng điện thoại ở góc chụp tự nhiên (`top_down` hoặc `angled` ~45°), tránh dính mặt người/thông tin cá nhân.",
        "5. Lưu ảnh vào `benchmarks/A_vision/images_user_supplied/` và điền tên file vào cột `dish_photo_filename`.",
        "6. Chạy lại `run_bench_a.py` và `compute_summary.py` với phiên bản `v2` (giữ nguyên bộ `v1` đã đóng băng).",
    ]
    (A_DIR / "A_weighing_protocol.md").write_text(
        "\n".join(wmd) + "\n", encoding="utf-8"
    )

    # Freeze Benchmark A v1 BEFORE evaluation!
    record_freeze(
        "A_vision",
        [
            A_DIR / "A_golden.csv",
            A_DIR / "A_instances_gt.csv",
            A_DIR / "A_image_manifest.csv",
            A_DIR / "A_class_coverage.csv",
            *IMG_OUT_DIR.glob("*.jpg"),
            *YOLO_DIR.glob("*.txt"),
        ],
        version=version,
    )

    present = sum(1 for r in cov_rows if r["actual_count"] > 0)
    low_cnt = sum(1 for r in cov_rows if r["low_sample"])
    print(
        f"Frozen A {version}: {len(golden_rows)} images, {present}/57 classes, {low_cnt} low_sample classes."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
