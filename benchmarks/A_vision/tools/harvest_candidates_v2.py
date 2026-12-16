"""Second targeted wave of CC-licensed 2-dish meal candidate harvesting (Wikimedia Commons + Openverse).

Appends to benchmarks/A_vision/candidates_manifest.csv without duplicating existing URLs, SHA-256,
or near-duplicate dHashes, focusing on high-yield 2-dish pairs covering all 57 VietFood classes.
"""

from __future__ import annotations

import csv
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
CAND_DIR.mkdir(parents=True, exist_ok=True)
MANIFEST = A_DIR / "candidates_manifest.csv"

UA = "NutriPlanBenchmark/1.1 (INT2041 academic project; contact: uet-group10)"

SEARCH_PLANS_V2 = [
    # High-yield 2-dish pairs covering wide variety of the 57 supported classes
    ("burger and fries", "Hamburger+Khoai tay chien"),
    ("hamburger french fries", "Hamburger+Khoai tay chien"),
    ("cheeseburger fries", "Hamburger+Khoai tay chien"),
    ("vietnamese pho spring rolls", "Pho+Goi cuon"),
    ("pho and egg rolls", "Pho+Cha gio"),
    ("banh mi and pho", "Banh mi+Pho"),
    ("banh mi bo kho", "Banh mi+Bo kho"),
    ("beef stew baguette", "Bo kho+Banh mi"),
    ("vietnamese rice and soup", "Com+Canh"),
    ("rice and soup bowl", "Com+Canh"),
    ("rice and grilled pork", "Com+Thit nuong"),
    ("rice and roast chicken", "Com+Thit ga"),
    ("rice and fried fish", "Com+Ca"),
    ("rice and braised pork", "Com+Thit kho"),
    ("rice and vegetables plate", "Com+Rau"),
    ("rice and roast pork", "Com+Heo quay"),
    ("rice and bitter melon soup", "Com+Kho qua thit"),
    ("rice and mushrooms", "Com+Nam"),
    ("rice and broccoli", "Com+Bong cai"),
    ("rice and tomatoes", "Com+Ca chua"),
    ("sticky rice and chicken", "Xoi+Thit ga"),
    ("sticky rice and pork", "Xoi+Heo quay"),
    ("sticky rice and sausage", "Xoi+Cha"),
    ("spring rolls and egg rolls", "Goi cuon+Cha gio"),
    ("vermicelli grilled pork", "Bun+Thit nuong"),
    ("vermicelli spring rolls", "Bun+Cha gio"),
    ("bun cha gio", "Bun+Cha gio"),
    ("bun thit nuong", "Bun+Thit nuong"),
    ("com tam suon cha", "Com tam+Canh/Rau"),
    ("com suon canh", "Com+Thit nuong/Canh"),
    ("com ga xoi mo", "Com chien ga+Canh/Rau"),
    ("com chien duong chau", "Com chien duong chau+Canh/Rau"),
    ("bread and cheese", "Banh mi+Pho mai"),
    ("baguette cheese", "Banh mi+Pho mai"),
    ("broccoli and mushrooms", "Bong cai+Nam"),
    ("tomato and broccoli", "Ca chua+Bong cai"),
    ("bell pepper and tomato", "Ot chuong+Ca chua"),
    ("bell pepper and broccoli", "Ot chuong+Bong cai"),
    ("bell pepper and mushroom", "Ot chuong+Nam"),
    ("fried chicken french fries", "Thit ga+Khoai tay chien"),
    ("roast chicken vegetables", "Thit ga+Rau"),
    ("grilled fish lime", "Ca+Chanh"),
    ("fried fish rice", "Ca+Com"),
    ("vietnamese hot pot", "Lau+Rau/Bun"),
    ("snails lemongrass vietnam", "Oc+Chanh"),
    ("crab soup vietnam", "Sup cua+Banh mi/Cha gio"),
    ("banana blossom salad", "Nom hoa chuoi+Banh trang/Thit ga"),
    ("banh chung dua mon", "Banh chung+Cu kieu/Dua chua"),
    ("banh chung gio cha", "Banh chung+Cha"),
    ("banh beo chen", "Banh beo+Cha"),
    ("banh xeo rau song", "Banh xeo+Rau"),
    ("banh khot rau", "Banh khot+Rau"),
    ("banh cuon cha lua", "Banh cuon+Cha"),
    ("banh trang cuon", "Banh trang+Rau/Thit"),
    ("mi quang banh trang", "Mi Quang+Banh trang"),
    ("hu tieu rau", "Hu tieu+Rau/Chanh"),
    ("pho lime herbs", "Pho+Chanh/Rau"),
    ("bun bo hue rau", "Bun bo Hue+Rau"),
    ("bun rieu rau", "Bun rieu+Rau"),
    ("bun mam rau", "Bun mam+Rau"),
    ("bun cha ca rau", "Bun cha ca+Rau"),
    ("banh canh chanh", "Banh canh+Chanh"),
    ("cao lau rau", "Cao lau+Rau"),
    ("chao long quay", "Chao long+Long heo"),
    ("bo la lot rau", "Bo la lot+Rau/Bun"),
    ("macaroni beef stir fry", "Nui xao bo+Ca chua/Rau"),
    ("noodles stir fry vegetables", "Mi+Rau"),
    ("pickled eggplant soup", "Ca phao+Canh"),
    ("pickled mustard greens pork", "Dua chua+Thit kho"),
    ("vietnamese meal two dishes", "2-dish meal"),
    ("vietnamese lunch tray", "2-dish tray"),
    ("vietnamese home meal", "2-dish home meal"),
]

REJECT_TITLE_RE = re.compile(
    r"(airline|airport|cheetah|museum|flag|map|logo|icon|diagram|cartoon|drawing|poster|menu\s+board|portrait|selfie|wedding|street\s+sign|building|restaurant|shop|store|stall|sign|obama|president|crowd|people|eating|flower|blossom|tree|garden|market|vendor)",
    re.IGNORECASE,
)

ALLOWED_LIC_RE = re.compile(r"(cc0|public\s*domain|pd|cc[\s-]*by(\s*-?sa)?)", re.IGNORECASE)
FORBIDDEN_LIC_RE = re.compile(r"(nc|nd|non-?commercial|no-?deriv|all\s*rights|copyrighted|fair\s*use)", re.IGNORECASE)


def license_ok(lic: str) -> bool:
    if not lic:
        return False
    if FORBIDDEN_LIC_RE.search(lic):
        return False
    return bool(ALLOWED_LIC_RE.search(lic))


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


def fetch_json(url: str, timeout: float = 15.0) -> dict | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def fetch_bytes(url: str, timeout: float = 18.0) -> bytes | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception:
        return None


def search_openverse(query: str, per_page: int = 12) -> list[dict]:
    params = urllib.parse.urlencode(
        {
            "q": query,
            "license_type": "commercial,modification",
            "page_size": per_page,
            "mature": "false",
        }
    )
    data = fetch_json(f"https://api.openverse.org/v1/images/?{params}")
    if not data:
        return []
    out = []
    for item in data.get("results") or []:
        lic = f"CC-{str(item.get('license') or '').upper()} {item.get('license_version') or ''}".strip()
        if str(item.get("license") or "").lower() in ("cc0", "pdm"):
            lic = "CC0" if str(item.get("license")).lower() == "cc0" else "Public domain"
        out.append(
            {
                "title": item.get("title") or query,
                "source": f"openverse:{item.get('source') or 'unknown'}",
                "source_url": item.get("url") or "",
                "page_url": item.get("foreign_landing_url") or "",
                "author": item.get("creator") or "Unknown",
                "license": lic,
                "license_url": item.get("license_url") or "",
            }
        )
    return out


def search_wikimedia(query: str, limit: int = 10) -> list[dict]:
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "generator": "search",
            "gsrnamespace": "6",
            "gsrsearch": f"{query} filetype:bitmap",
            "gsrlimit": str(limit),
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|mime|size",
            "iiurlwidth": "1024",
            "format": "json",
        }
    )
    data = fetch_json(f"https://commons.wikimedia.org/w/api.php?{params}")
    if not data:
        return []
    pages = (data.get("query") or {}).get("pages") or {}
    out = []
    for p in pages.values():
        infos = p.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        if info.get("mime") not in ("image/jpeg", "image/png"):
            continue
        meta = info.get("extmetadata") or {}
        lic = (meta.get("LicenseShortName") or {}).get("value") or ""
        lic_url = (meta.get("LicenseUrl") or {}).get("value") or ""
        author = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value") or "Wikimedia contributor").strip()
        out.append(
            {
                "title": p.get("title") or query,
                "source": "wikimedia",
                "source_url": info.get("thumburl") or info.get("url") or "",
                "page_url": info.get("descriptionurl") or "",
                "author": author[:120],
                "license": lic,
                "license_url": lic_url,
            }
        )
    return out


def main() -> int:
    existing = read_csv(MANIFEST) if MANIFEST.is_file() else []
    seen_urls = {r["source_url"] for r in existing if r.get("source_url")}
    seen_shas = {r["sha256"] for r in existing if r.get("sha256")}
    seen_phashes = [r["phash"] for r in existing if r.get("phash") and len(r["phash"]) == 16]
    # Also include repo images for leakage prevention
    for folder in (REPO_ROOT / "data", REPO_ROOT / "tests/fixtures", REPO_ROOT / "frontend/src/assets"):
        if folder.is_dir():
            for p in folder.rglob("*"):
                if p.suffix.lower() in (".jpg", ".jpeg", ".png") and p.is_file():
                    try:
                        raw = p.read_bytes()
                        seen_shas.add(hashlib.sha256(raw).hexdigest())
                        with Image.open(io.BytesIO(raw)) as im:
                            seen_phashes.append(compute_dhash(im))
                    except Exception:
                        pass

    next_num = len(existing) + 1
    added = 0
    rejected = 0
    target_new = 420
    fields = [
        "cand_id", "query", "hint", "title", "image_file", "source", "source_url",
        "page_url", "author", "license", "license_url", "retrieved_at",
        "width_px", "height_px", "file_size_kb", "sha256", "phash", "status", "reject_reason",
    ]

    for query, hint in SEARCH_PLANS_V2:
        if added >= target_new:
            break
        items = search_openverse(query, per_page=10) + search_wikimedia(query, limit=8)
        time.sleep(0.15)
        per_q_added = 0
        for item in items:
            if added >= target_new or per_q_added >= 7:
                break
            url = item["source_url"]
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            title = str(item["title"])
            if REJECT_TITLE_RE.search(title):
                continue
            if not license_ok(item["license"]):
                rejected += 1
                existing.append({
                    "cand_id": f"CAND-{next_num:04d}", "query": query, "hint": hint, "title": title[:120],
                    "image_file": "", "source": item["source"], "source_url": url, "page_url": item["page_url"],
                    "author": item["author"], "license": item["license"], "license_url": item["license_url"],
                    "retrieved_at": utc_now_iso(), "width_px": "", "height_px": "", "file_size_kb": "",
                    "sha256": "", "phash": "", "status": "rejected", "reject_reason": "non_reusable_license",
                })
                next_num += 1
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
                        existing.append({
                            "cand_id": f"CAND-{next_num:04d}", "query": query, "hint": hint, "title": title[:120],
                            "image_file": "", "source": item["source"], "source_url": url, "page_url": item["page_url"],
                            "author": item["author"], "license": item["license"], "license_url": item["license_url"],
                            "retrieved_at": utc_now_iso(), "width_px": w, "height_px": h,
                            "file_size_kb": round(len(raw) / 1024.0, 1), "sha256": sha, "phash": "",
                            "status": "rejected", "reject_reason": "resolution_under_320px",
                        })
                        next_num += 1
                        continue
                    ph = compute_dhash(im)
                    if any(hamming_hex(ph, p) <= 6 for p in seen_phashes):
                        rejected += 1
                        existing.append({
                            "cand_id": f"CAND-{next_num:04d}", "query": query, "hint": hint, "title": title[:120],
                            "image_file": "", "source": item["source"], "source_url": url, "page_url": item["page_url"],
                            "author": item["author"], "license": item["license"], "license_url": item["license_url"],
                            "retrieved_at": utc_now_iso(), "width_px": w, "height_px": h,
                            "file_size_kb": round(len(raw) / 1024.0, 1), "sha256": sha, "phash": ph,
                            "status": "rejected", "reject_reason": "duplicate_or_repo_leakage",
                        })
                        next_num += 1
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
            per_q_added += 1
        # Checkpoint manifest every query
        write_csv(MANIFEST, fields, existing)

    print(f"Wave 2 complete: +{added} new candidates, +{rejected} rejected, total rows={len(existing)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

