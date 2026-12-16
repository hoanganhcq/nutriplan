"""Generate compact 3x3 contact sheets (<220 KB JPEG, <=1140px) with 0.0-1.0 coordinate grids
for independent human/agent curation of Benchmark A 2-dish Vietnamese meal candidates.

NEVER calls NutriPlan's YOLO11m or FoodCNNv2 model.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BENCH_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BENCH_ROOT.parent
A_DIR = BENCH_ROOT / "A_vision"
OUT_DIR = REPO_ROOT / ".dev-logs/benchmark-a-sheets"


def load_57_classes() -> list[dict]:
    cfg = json.loads(
        (REPO_ROOT / "ai/models/vietfood/config.json").read_text(encoding="utf-8")
    )
    mp = json.loads(
        (REPO_ROOT / "data/knowledge_base/vietfood/data/model_mapping.json").read_text(
            encoding="utf-8"
        )
    )
    sup_ids = set(cfg["recognition"]["supported_class_ids"])
    allergens_by_fid: dict[str, set[str]] = {}
    with (REPO_ROOT / "data/knowledge_base/vietfood/data/food_allergens.csv").open(
        encoding="utf-8-sig"
    ) as f:
        for row in csv.DictReader(f):
            if row.get("status") in ("contains", "possible"):
                allergens_by_fid.setdefault(row["food_id"], set()).add(
                    row["allergen_code"]
                )
    out = []
    for m in sorted(mp["entries"], key=lambda x: x["dataset_class_id"]):
        cid = m["dataset_class_id"]
        if cid in sup_ids and m.get("supported_output"):
            cands = m.get("candidate_food_ids") or []
            fid = cands[0] if cands else ""
            al_set: set[str] = set()
            for cfid in cands:
                al_set |= allergens_by_fid.get(cfid, set())
            out.append(
                {
                    "class_id": cid,
                    "class_name": m["model_label"],
                    "food_id": fid,
                    "food_name_vi": m.get("name_vi") or m["model_label"],
                    "allergens": sorted(al_set),
                }
            )
    return out


def make_sheets(
    manifest_path: Path,
    start_idx: int = 0,
    limit_sheets: int = 0,
    prefix: str = "sheet",
    ids: list[str] | None = None,
    out_dir: Path = OUT_DIR,
) -> list[Path]:
    with manifest_path.open(encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["status"] == "candidate"]
    if ids is not None:
        index = {row["cand_id"]: row for row in rows}
        rows = [index[cid] for cid in ids if cid in index]
    out_dir.mkdir(parents=True, exist_ok=True)

    tile_w, tile_h = 370, 290
    hdr_h = 26
    pad = 8
    cols, r_cnt = 3, 3
    per_sheet = cols * r_cnt
    sheet_w = cols * tile_w + (cols + 1) * pad
    sheet_h = r_cnt * (tile_h + hdr_h) + (r_cnt + 1) * pad

    try:
        font = ImageFont.truetype("arial.ttf", 12)
        font_sm = ImageFont.truetype("arial.ttf", 10)
    except Exception:
        font = ImageFont.load_default()
        font_sm = font

    created: list[Path] = []
    total_sheets = (len(rows) + per_sheet - 1) // per_sheet
    end_sheet = (
        total_sheets
        if limit_sheets <= 0
        else min(total_sheets, start_idx + limit_sheets)
    )

    for s_idx in range(start_idx, end_sheet):
        chunk = rows[s_idx * per_sheet : (s_idx + 1) * per_sheet]
        canvas = Image.new("RGB", (sheet_w, sheet_h), (245, 247, 250))
        draw = ImageDraw.Draw(canvas)
        for i, row in enumerate(chunk):
            r = i // cols
            c = i % cols
            x0 = pad + c * (tile_w + pad)
            y0 = pad + r * (tile_h + hdr_h + pad)

            # Header bar
            draw.rectangle([x0, y0, x0 + tile_w, y0 + hdr_h], fill=(30, 41, 59))
            lbl = f"{row['cand_id']} | {row['query'][:20]} | {row['title'][:22]}"
            draw.text((x0 + 4, y0 + 5), lbl, fill=(255, 255, 255), font=font)

            # Load image stretched cleanly into tile_w x tile_h so normalized (0..1) grid is exact!
            img_path = A_DIR / row["image_file"]
            iy0 = y0 + hdr_h
            if img_path.is_file():
                try:
                    with Image.open(img_path) as im:
                        im = im.convert("RGB").resize(
                            (tile_w, tile_h), Image.Resampling.LANCZOS
                        )
                        canvas.paste(im, (x0, iy0))
                except Exception:
                    draw.rectangle(
                        [x0, iy0, x0 + tile_w, iy0 + tile_h], fill=(200, 100, 100)
                    )

            # Draw subtle 0.2 grid lines (0.2, 0.4, 0.6, 0.8) for exact normalized bbox reading
            for frac in (0.2, 0.4, 0.6, 0.8):
                gx = int(x0 + frac * tile_w)
                gy = int(iy0 + frac * tile_h)
                draw.line([(gx, iy0), (gx, iy0 + tile_h)], fill=(255, 255, 0), width=1)
                draw.line([(x0, gy), (x0 + tile_w, gy)], fill=(255, 255, 0), width=1)
                tag = f"{int(frac * 10)}"
                draw.rectangle([gx - 7, iy0 + 1, gx + 7, iy0 + 12], fill=(0, 0, 0))
                draw.text((gx - 4, iy0 + 1), tag, fill=(255, 255, 0), font=font_sm)
                draw.rectangle([x0 + 1, gy - 6, x0 + 13, gy + 6], fill=(0, 0, 0))
                draw.text((x0 + 3, gy - 6), tag, fill=(255, 255, 0), font=font_sm)

        out_path = out_dir / f"{prefix}_{s_idx:02d}.jpg"
        canvas.save(out_path, format="JPEG", quality=68, optimize=True)
        if out_path.stat().st_size >= 250_000:
            canvas.save(out_path, format="JPEG", quality=56, optimize=True)
        created.append(out_path)
    return created


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--ids", nargs="+")
    parser.add_argument("--prefix", default="sheet")
    args = parser.parse_args()
    sheets = make_sheets(
        A_DIR / "candidates_manifest.csv",
        args.start,
        args.limit,
        args.prefix,
        args.ids,
    )
    print(f"{len(sheets)} sheets in {OUT_DIR}")
