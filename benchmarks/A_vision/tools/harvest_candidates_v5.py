"""Wave 5 targeted high-yield CC-licensed 2-dish meal harvester for Benchmark A v1.

Focuses on Vietnamese 2-dish meals and underrepresented supported classes
(Pho, Banh xeo, Banh cuon, Bo kho, Bun cha, Ca, Com, Thit ga, Canh, Banh mi,
Goi cuon, Cha gio, Bong cai, Pho mai, Ca chua, Khoai tay chien) with strict
CC0/PD/CC-BY/CC-BY-SA license_url and saved-file SHA-256 + dHash verification.
"""

from __future__ import annotations

import hashlib
import io
import re
import sys
import time
from pathlib import Path
from PIL import Image, ImageOps

BENCH_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BENCH_ROOT.parent
sys.path.insert(0, str(BENCH_ROOT))

from common.csv_utils import read_csv, sha256_file, utc_now_iso, write_csv
from A_vision.tools.harvest_candidates_v4 import (
    A_DIR,
    CAND_DIR,
    MANIFEST,
    REJECT_TITLE_RE,
    compute_dhash,
    fetch_bytes,
    hamming_hex,
    license_ok,
    search_openverse,
    search_wikimedia,
)

CC_URL_RE = re.compile(
    r"https?://creativecommons\.org/(?:licenses/by(?:-sa)?/[0-9.]+"
    r"(?:/[a-z-]+)?|publicdomain/(?:zero|mark)/1\.0)(?:/deed\.[\w-]+)?/?"
)

OPENVERSE_WAVE5 = [
    # Vietnamese & soup+dry combos (high class diversity)
    ("vietnamese pho herbs", "Pho+Rau", 1),
    ("vietnamese pho herbs", "Pho+Rau", 2),
    ("pho bean sprouts", "Pho+Rau", 1),
    ("vietnamese bun cha", "Bun cha+Bun", 3),
    ("vietnamese banh xeo", "Banh xeo+Rau", 3),
    ("vietnamese spring rolls", "Goi cuon/Cha gio+Rau", 2),
    ("vietnamese spring rolls", "Goi cuon/Cha gio+Rau", 3),
    ("vietnamese bo kho baguette", "Bo kho+Banh mi", 1),
    ("vietnamese chicken rice", "Thit ga+Com", 1),
    ("grilled fish rice", "Ca+Com", 1),
    ("grilled fish rice", "Ca+Com", 2),
    ("roast chicken broccoli", "Thit ga+Bong cai", 1),
    ("chicken broccoli plate", "Thit ga+Bong cai", 1),
    ("tomato soup baguette", "Canh+Banh mi", 1),
    ("soup and bread bowl", "Canh+Banh mi", 1),
    ("soup and bread", "Canh+Banh mi", 3),
    ("tomato and mozzarella", "Ca chua+Pho mai", 1),
    ("bread and cheese plate", "Banh mi+Pho mai", 1),
    ("fried chicken and rice", "Thit ga+Com", 2),
    # Proven high-yield 2-dish combos for safety margin
    ("fish and chips", "Ca+Khoai tay chien", 4),
    ("fish and chips", "Ca+Khoai tay chien", 5),
    ("fried chicken fries", "Thit ga+Khoai tay chien", 3),
    ("chicken wings fries", "Thit ga+Khoai tay chien", 3),
    ("hamburger fries", "Hamburger+Khoai tay chien", 4),
    ("cheeseburger fries", "Hamburger+Khoai tay chien", 4),
]

WIKI_WAVE5 = [
    ("Phở rau thơm", "Pho+Rau"),
    ("Bún chả", "Bun cha+Bun"),
    ("Bánh xèo rau sống", "Banh xeo+Rau"),
    ("Bánh mì bò kho", "Banh mi+Bo kho"),
    ("Cơm gà", "Com+Thit ga"),
    ("Cá kho cơm", "Ca+Com"),
]


def main() -> int:
    existing = read_csv(MANIFEST)
    seen_urls = {r["source_url"] for r in existing if r.get("source_url")}
    seen_shas = {r["sha256"] for r in existing if r.get("sha256")}
    seen_phashes = [
        r["phash"] for r in existing if r.get("phash") and len(r["phash"]) == 16
    ]
    for folder in (
        REPO_ROOT / "data/FE_images",
        REPO_ROOT / "data/continuous_learning",
        REPO_ROOT / "tests/fixtures",
        REPO_ROOT / "frontend/src/assets",
    ):
        if folder.is_dir():
            for p in folder.rglob("*"):
                if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp") and p.is_file():
                    try:
                        seen_shas.add(sha256_file(p))
                        with Image.open(p) as im:
                            seen_phashes.append(compute_dhash(ImageOps.exif_transpose(im)))
                    except Exception:
                        pass

    start_num = len(existing) + 1
    next_num = start_num
    added_ids: list[str] = []
    target_new = 90
    fields = list(existing[0].keys())

    def ingest(query: str, hint: str, items: list[dict], cap: int = 5):
        nonlocal next_num
        per_q = 0
        for item in items:
            if len(added_ids) >= target_new or per_q >= cap:
                break
            url = item["source_url"]
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            title = str(item["title"])
            if REJECT_TITLE_RE.search(title):
                continue
            if not license_ok(item["license"]):
                continue
            lic_url = str(item.get("license_url") or "").strip()
            if not (
                item.get("page_url")
                and item.get("author")
                and CC_URL_RE.fullmatch(lic_url)
            ):
                continue
            raw = fetch_bytes(url)
            if not raw or len(raw) < 12000:
                continue
            raw_sha = hashlib.sha256(raw).hexdigest()
            if raw_sha in seen_shas:
                continue
            cid = f"CAND-{next_num:04d}"
            out_file = CAND_DIR / f"{cid}.jpg"
            try:
                with Image.open(io.BytesIO(raw)) as im:
                    im = ImageOps.exif_transpose(im)
                    w, h = im.size
                    if min(w, h) < 320:
                        continue
                    rgb = im.convert("RGB")
                    if max(w, h) > 1280:
                        rgb.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
                    rgb.save(out_file, format="JPEG", quality=88, optimize=True)
                # Compute final SHA-256 & dHash from the saved JPEG so finalize_bench_a matches 100%
                fsha = sha256_file(out_file)
                with Image.open(out_file) as saved:
                    saved = ImageOps.exif_transpose(saved)
                    fw, fh = saved.size
                    ph = compute_dhash(saved)
                if fsha in seen_shas or any(hamming_hex(ph, p) <= 6 for p in seen_phashes):
                    out_file.unlink(missing_ok=True)
                    continue
                fkb = round(out_file.stat().st_size / 1024.0, 1)
            except Exception:
                out_file.unlink(missing_ok=True)
                continue

            seen_shas.add(raw_sha)
            seen_shas.add(fsha)
            seen_phashes.append(ph)
            existing.append(
                {
                    "cand_id": cid,
                    "query": query,
                    "hint": hint,
                    "title": title[:120],
                    "image_file": f"candidates_raw/{cid}.jpg",
                    "source": item["source"],
                    "source_url": url,
                    "page_url": item["page_url"],
                    "author": item["author"],
                    "license": item["license"],
                    "license_url": lic_url,
                    "retrieved_at": utc_now_iso(),
                    "width_px": fw,
                    "height_px": fh,
                    "file_size_kb": fkb,
                    "sha256": fsha,
                    "phash": ph,
                    "status": "candidate",
                    "reject_reason": "",
                }
            )
            added_ids.append(cid)
            next_num += 1
            per_q += 1
        write_csv(MANIFEST, fields, existing)

    for q, hint in WIKI_WAVE5:
        if len(added_ids) >= target_new:
            break
        ingest(q, hint, search_wikimedia(q, limit=10), cap=5)
        time.sleep(0.15)

    for q, hint, pg in OPENVERSE_WAVE5:
        if len(added_ids) >= target_new:
            break
        ingest(q, hint, search_openverse(q, page=pg, per_page=12), cap=5)
        time.sleep(0.15)

    print(
        f"Wave 5 complete: +{len(added_ids)} new candidates ({added_ids[0] if added_ids else '-'}..{added_ids[-1] if added_ids else '-'}), total rows={len(existing)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

