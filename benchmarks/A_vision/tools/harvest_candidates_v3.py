"""Wave 3 high-yield CC-licensed 2-dish meal candidate harvester (Openverse + Wikimedia Commons).

Focuses on real-world, high-yield 2-dish pairings strictly from NutriPlan's 57 supported classes
to ensure Benchmark A reaches 140-160 clean, verified, zero-leakage 2-dish images.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from PIL import Image

BENCH_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BENCH_ROOT.parent
sys.path.insert(0, str(BENCH_ROOT))

from common.csv_utils import read_csv, utc_now_iso, write_csv

A_DIR = BENCH_ROOT / "A_vision"
CAND_DIR = A_DIR / "candidates_raw"
MANIFEST = A_DIR / "candidates_manifest.csv"

UA = "NutriPlanBenchmark/1.2 (INT2041 academic project; contact: uet-group10)"

SEARCH_PLANS_V3 = [
    ("fish and chips plate", "Ca+Khoai tay chien"),
    ("fried fish french fries", "Ca+Khoai tay chien"),
    ("grilled fish lemon plate", "Ca+Chanh"),
    ("baked fish broccoli", "Ca+Bong cai"),
    ("fried fish rice plate", "Ca+Com"),
    ("roast chicken french fries", "Thit ga+Khoai tay chien"),
    ("fried chicken fries plate", "Thit ga+Khoai tay chien"),
    ("chicken and broccoli plate", "Thit ga+Bong cai"),
    ("grilled chicken rice plate", "Thit ga+Com"),
    ("chicken and rice bowl", "Thit ga+Com"),
    ("roast chicken and rice", "Thit ga+Com"),
    ("chicken soup and rice", "Canh+Com"),
    ("soup and bread bowl", "Canh+Banh mi"),
    ("tomato soup bread", "Canh+Banh mi"),
    ("bread and cheese plate", "Banh mi+Pho mai"),
    ("baguette and cheese", "Banh mi+Pho mai"),
    ("cheese and tomatoes", "Pho mai+Ca chua"),
    ("burger and fries meal", "Hamburger+Khoai tay chien"),
    ("hamburger fries basket", "Hamburger+Khoai tay chien"),
    ("cheeseburger french fries", "Hamburger+Khoai tay chien"),
    ("veggie burger fries", "Hamburger+Khoai tay chien"),
    ("beef burger chips", "Hamburger+Khoai tay chien"),
    ("broccoli and mushrooms plate", "Bong cai+Nam"),
    ("broccoli and tomatoes", "Bong cai+Ca chua"),
    ("mushrooms and bell peppers", "Nam+Ot chuong"),
    ("tomatoes and bell peppers", "Ca chua+Ot chuong"),
    ("pork belly and rice", "Thit kho+Com"),
    ("roast pork and rice", "Heo quay+Com"),
    ("grilled pork rice", "Thit nuong+Com"),
    ("barbecue pork rice", "Thit nuong+Com"),
    ("rice and vegetables bowl", "Com+Rau"),
    ("rice and greens", "Com+Rau"),
    ("rice and soup meal", "Com+Canh"),
    ("noodles and spring rolls", "Mi+Cha gio"),
    ("noodles and vegetables bowl", "Mi+Rau"),
    ("noodles and chicken", "Mi+Thit ga"),
    ("noodles and mushrooms", "Mi+Nam"),
    ("vietnamese pho and spring rolls", "Pho+Goi cuon"),
    ("pho and summer rolls", "Pho+Goi cuon"),
    ("vietnamese vermicelli spring rolls", "Bun+Cha gio"),
    ("vietnamese vermicelli grilled pork", "Bun+Thit nuong"),
    ("vietnamese pancake herbs", "Banh xeo+Rau"),
    ("vietnamese steamed rice rolls", "Banh cuon+Cha"),
    ("vietnamese beef stew bread", "Bo kho+Banh mi"),
    ("vietnamese broken rice", "Com tam+Canh/Thit nuong"),
    ("vietnamese sticky rice chicken", "Xoi+Thit ga"),
    ("vietnamese hotpot greens", "Lau+Rau"),
    ("grilled fish herbs vietnam", "Ca+Rau"),
    ("spring rolls and lettuce", "Cha gio+Rau"),
    ("fresh spring rolls herbs", "Goi cuon+Rau"),
]

REJECT_TITLE_RE = re.compile(
    r"(airline|airport|cheetah|museum|flag|map|logo|icon|diagram|cartoon|drawing|poster|menu|portrait|selfie|wedding|sign|building|restaurant|shop|store|stall|obama|president|crowd|people|eating|flower|blossom|tree|garden|market|vendor|supermarket|grocery|field|farm|art|painting|vector|clipart)",
    re.IGNORECASE,
)
ALLOWED_LIC_RE = re.compile(r"(cc0|public\s*domain|pd|cc[\s-]*by(\s*-?sa)?)", re.IGNORECASE)
FORBIDDEN_LIC_RE = re.compile(r"(nc|nd|non-?commercial|no-?deriv|all\s*rights|copyrighted|fair\s*use)", re.IGNORECASE)


def license_ok(lic: str) -> bool:
    return bool(lic) and not FORBIDDEN_LIC_RE.search(lic) and bool(ALLOWED_LIC_RE.search(lic))


def compute_dhash(img: Image.Image, hash_size: int = 8) -> str:
    g = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    px = list(g.get_flattened_data()) if hasattr(g, "get_flattened_data") else list(g.getdata())
    bits = 0
    for r in range(hash_size):
        row = px[r * (hash_size + 1) : (r + 1) * (hash_size + 1)]
        for c in range(hash_size):
            bits = (bits << 1) | (1 if row[c] > row[c + 1] else 0)
    return f"{bits:016x}"


def hamming_hex(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def fetch_json(url: str, timeout: float = 12.0) -> dict | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def fetch_bytes(url: str, timeout: float = 15.0) -> bytes | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception:
        return None


def search_openverse(query: str, per_page: int = 12) -> list[dict]:
    params = urllib.parse.urlencode({"q": query, "license_type": "commercial,modification", "page_size": per_page, "mature": "false"})
    data = fetch_json(f"https://api.openverse.org/v1/images/?{params}")
    if not data:
        return []
    out = []
    for item in data.get("results") or []:
        lcode = str(item.get("license") or "").lower()
        lic = "CC0" if lcode == "cc0" else ("Public domain" if lcode == "pdm" else f"CC-{lcode.upper()} {item.get('license_version') or ''}".strip())
        out.append({
            "title": item.get("title") or query,
            "source": f"openverse:{item.get('source') or 'unknown'}",
            "source_url": item.get("url") or "",
            "page_url": item.get("foreign_landing_url") or "",
            "author": item.get("creator") or "Unknown",
            "license": lic,
            "license_url": item.get("license_url") or "",
        })
    return out


def main() -> int:
    existing = read_csv(MANIFEST)
    seen_urls = {r["source_url"] for r in existing if r.get("source_url")}
    seen_shas = {r["sha256"] for r in existing if r.get("sha256")}
    seen_phashes = [r["phash"] for r in existing if r.get("phash") and len(r["phash"]) == 16]
    next_num = len(existing) + 1
    added = 0
    rejected = 0
    target_new = 320
    fields = list(existing[0].keys())

    for query, hint in SEARCH_PLANS_V3:
        if added >= target_new:
            break
        items = search_openverse(query, per_page=12)
        time.sleep(0.12)
        per_q = 0
        for item in items:
            if added >= target_new or per_q >= 8:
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
            raw = fetch_bytes(url)
            if not raw or len(raw) < 12000:
                continue
            sha = hashlib.sha256(raw).hexdigest()
            if sha in seen_shas:
                continue
            try:
                with Image.open(io.BytesIO(raw)) as im:
                    w, h = im.size
                    if min(w, h) < 320:
                        rejected += 1
                        continue
                    ph = compute_dhash(im)
                    if any(hamming_hex(ph, p) <= 6 for p in seen_phashes):
                        rejected += 1
                        continue
                    cid = f"CAND-{next_num:04d}"
                    out_file = CAND_DIR / f"{cid}.jpg"
                    rgb = im.convert("RGB")
                    if max(w, h) > 1280:
                        rgb.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
                    rgb.save(out_file, format="JPEG", quality=88, optimize=True)
                    fw, fh = rgb.size
                    fkb = round(out_file.stat().st_size / 1024.0, 1)
                    fsha = hashlib.sha256(out_file.read_bytes()).hexdigest()
            except Exception:
                continue
            seen_shas.add(sha)
            seen_shas.add(fsha)
            seen_phashes.append(ph)
            existing.append({
                "cand_id": cid, "query": query, "hint": hint, "title": title[:120],
                "image_file": f"candidates_raw/{cid}.jpg", "source": item["source"], "source_url": url,
                "page_url": item["page_url"], "author": item["author"], "license": item["license"],
                "license_url": item["license_url"], "retrieved_at": utc_now_iso(),
                "width_px": fw, "height_px": fh, "file_size_kb": fkb, "sha256": fsha, "phash": ph,
                "status": "candidate", "reject_reason": "",
            })
            next_num += 1
            added += 1
            per_q += 1
        write_csv(MANIFEST, fields, existing)

    print(f"Wave 3 complete: +{added} new candidates, +{rejected} rejected, total rows={len(existing)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

