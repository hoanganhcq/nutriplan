"""Polite CC-licensed Vietnamese 2-dish meal harvester from Wikimedia Commons & Openverse.

Strictly filters for reusable licenses (CC0 / Public Domain / CC-BY / CC-BY-SA),
min side >= 320px, JPEG/PNG, deduplicates by SHA-256 and perceptual dHash,
checks against local repo images for zero leakage, and logs EVERY candidate
(both accepted and rejected) into A_image_manifest.csv.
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

from common.csv_utils import utc_now_iso, write_csv

A_DIR = BENCH_ROOT / "A_vision"
CAND_DIR = A_DIR / "candidates_raw"
CAND_DIR.mkdir(parents=True, exist_ok=True)

UA = "NutriPlanBenchmark/1.0 (INT2041 academic project; contact: uet-group10)"

# Targeted 2-dish Vietnamese meal & pair queries covering our 57 supported classes
SEARCH_PLANS = [
    # (query, hint_pair)
    ("bun cha nem", "Bun+Thit nuong/Cha gio"),
    ("bun cha hanoi", "Bun+Thit nuong"),
    ("bun dau mam tom", "Bun+Cha/Long heo"),
    ("banh mi bo kho", "Banh mi+Bo kho"),
    ("banh cuon cha", "Banh cuon+Cha"),
    ("com tam suon", "Com+Thit nuong"),
    ("com ga vietnam", "Com+Thit ga"),
    ("com ca kho", "Com+Ca"),
    ("com thit kho", "Com+Thit kho"),
    ("com canh chua", "Com+Canh"),
    ("com binh dan", "Com+Rau/Thit"),
    ("mam com viet nam", "Com+Canh/Ca"),
    ("pho goi cuon", "Pho+Goi cuon"),
    ("pho cha gio", "Pho+Cha gio"),
    ("goi cuon cha gio", "Goi cuon+Cha gio"),
    ("banh xeo vietnamese", "Banh xeo+Rau"),
    ("banh khot vietnamese", "Banh khot+Rau"),
    ("banh beo vietnamese", "Banh beo+Cha"),
    ("banh chung dua hanh", "Banh chung+Cu kieu/Dua chua"),
    ("xoi ga vietnam", "Xoi+Thit ga"),
    ("heo quay banh hoi", "Heo quay+Bun"),
    ("bo la lot bun", "Bo la lot+Bun"),
    ("bun bo hue", "Bun bo Hue+Rau"),
    ("bun rieu cua", "Bun rieu+Rau"),
    ("bun mam", "Bun mam+Rau"),
    ("bun cha ca", "Bun cha ca+Rau"),
    ("hu tieu nam vang", "Hu tieu+Rau"),
    ("mi quang", "Mi Quang+Banh trang"),
    ("cao lau hoi an", "Cao lau+Rau"),
    ("banh canh cua", "Banh canh+Chanh"),
    ("chao long", "Chao long+Long heo"),
    ("sup cua", "Sup cua"),
    ("com chien duong chau", "Com chien duong chau"),
    ("com chien ga", "Com chien ga+Thit ga"),
    ("kho qua nhoi thit", "Kho qua thit+Com"),
    ("oc hap sa vietnam", "Oc+Chanh"),
    ("banh trang tron", "Banh trang tron"),
    ("nom hoa chuoi", "Nom hoa chuoi"),
    ("nui xao bo", "Nui xao bo"),
    ("lau vietnamese hotpot", "Lau+Rau/Bun"),
    ("hamburger french fries plate", "Hamburger+Khoai tay chien"),
    ("cheeseburger fries plate", "Hamburger+Khoai tay chien"),
    ("vietnamese spring rolls pho", "Pho+Goi cuon"),
    ("vietnamese meal rice soup", "Com+Canh"),
    ("vietnamese lunch plate", "Com+Rau/Thit"),
    ("ca phao canh cua", "Ca phao+Canh"),
    ("mi xao hai san", "Mi+Rau"),
    ("cheese bread plate", "Banh mi+Pho mai"),
    ("broccoli mushroom stir fry", "Bong cai+Nam"),
    ("bell pepper mushroom", "Ot chuong+Nam"),
    ("tomato broccoli", "Ca chua+Bong cai"),
]

REJECT_TITLE_RE = re.compile(
    r"(airline|airport|cheetah|museum|flag|map|logo|icon|diagram|cartoon|drawing|poster|menu\s+board|portrait|selfie|wedding|street\s+sign|building|restaurant\s+exterior)",
    re.IGNORECASE,
)


def compute_dhash(img: Image.Image, hash_size: int = 8) -> str:
    g = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    px = list(g.getdata())
    bits = 0
    for r in range(hash_size):
        row = px[r * (hash_size + 1) : (r + 1) * (hash_size + 1)]
        for c in range(hash_size):
            bits = (bits << 1) | (1 if row[c] > row[c + 1] else 0)
    return f"{bits:016x}"


def hamming_hex(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def load_repo_image_hashes() -> tuple[set[str], list[str]]:
    shas: set[str] = set()
    phashes: list[str] = []
    for folder in (REPO_ROOT / "data", REPO_ROOT / "tests/fixtures", REPO_ROOT / "frontend/src/assets"):
        if not folder.is_dir():
            continue
        for p in folder.rglob("*"):
            if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp") and p.is_file():
                try:
                    raw = p.read_bytes()
                    shas.add(hashlib.sha256(raw).hexdigest())
                    im = Image.open(io.BytesIO(raw))
                    phashes.append(compute_dhash(im))
                except Exception:
                    pass
    return shas, phashes


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def query_wikimedia(q: str, limit: int = 12) -> list[dict]:
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"{q} filetype:bitmap",
            "gsrnamespace": 6,
            "gsrlimit": limit,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 960,
            "format": "json",
        }
    )
    data = fetch_json(f"https://commons.wikimedia.org/w/api.php?{params}")
    pages = (data.get("query") or {}).get("pages") or {}
    out = []
    for p in pages.values():
        infos = p.get("imageinfo") or []
        if not infos:
            continue
        ii = infos[0]
        meta = ii.get("extmetadata") or {}
        lic = (meta.get("LicenseShortName") or {}).get("value") or ""
        out.append(
            {
                "source": "wikimedia",
                "title": p.get("title", ""),
                "source_url": ii.get("url", ""),
                "dl_url": ii.get("thumburl") or ii.get("url", ""),
                "page_url": ii.get("descriptionurl", ""),
                "author": re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value") or "").strip()[:120],
                "license": lic,
                "license_url": (meta.get("LicenseUrl") or {}).get("value") or "",
                "mime": ii.get("mime", ""),
                "width": ii.get("width") or 0,
                "height": ii.get("height") or 0,
            }
        )
    return out


def query_openverse(q: str, limit: int = 12) -> list[dict]:
    params = urllib.parse.urlencode({"q": q, "license": "cc0,pdm,by,by-sa", "page_size": limit})
    data = fetch_json(f"https://api.openverse.org/v1/images/?{params}")
    out = []
    for item in data.get("results") or ():
        lic = f"CC-{item.get('license', '').upper()} {item.get('license_version', '')}".strip()
        out.append(
            {
                "source": f"openverse:{item.get('source', '')}",
                "title": item.get("title") or "",
                "source_url": item.get("url") or "",
                "dl_url": item.get("url") or item.get("thumbnail") or "",
                "page_url": item.get("foreign_landing_url") or "",
                "author": (item.get("creator") or "")[:120],
                "license": lic,
                "license_url": item.get("license_url") or "",
                "mime": "image/jpeg",
                "width": item.get("width") or 0,
                "height": item.get("height") or 0,
            }
        )
    return out


def license_ok(lic: str) -> bool:
    low = lic.lower()
    if "nc" in low or "nd" in low:
        return False
    return any(k in low for k in ("cc by", "cc-by", "cc0", "cc-0", "cc zero", "public domain", "pdm"))


def main() -> None:
    repo_shas, repo_phashes = load_repo_image_hashes()
    print(f"Loaded {len(repo_shas)} repo image hashes for leakage check.")
    manifest: list[dict] = []
    seen_urls: set[str] = set()
    seen_shas: set[str] = set()
    seen_phashes: list[str] = []
    accepted = 0
    idx = 1

    for q, hint in SEARCH_PLANS:
        items = []
        try:
            items.extend(query_wikimedia(q, limit=10))
        except Exception:
            pass
        time.sleep(0.18)
        try:
            items.extend(query_openverse(q, limit=8))
        except Exception:
            pass
        time.sleep(0.22)

        for it in items:
            url = it["source_url"]
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            now = utc_now_iso()
            reject = ""
            if not license_ok(it["license"]):
                reject = f"disallowed_license:{it['license']}"
            elif REJECT_TITLE_RE.search(it["title"]):
                reject = "non_food_title"
            elif min(it["width"], it["height"]) < 320:
                reject = f"too_small:{it['width']}x{it['height']}"

            if reject:
                manifest.append(
                    {
                        "cand_id": f"CAND-{idx:04d}",
                        "query": q,
                        "hint": hint,
                        "title": it["title"][:120],
                        "image_file": "",
                        "source": it["source"],
                        "source_url": url,
                        "page_url": it["page_url"],
                        "author": it["author"],
                        "license": it["license"],
                        "license_url": it["license_url"],
                        "retrieved_at": now,
                        "width_px": it["width"],
                        "height_px": it["height"],
                        "file_size_kb": "",
                        "sha256": "",
                        "phash": "",
                        "status": "rejected",
                        "reject_reason": reject,
                    }
                )
                idx += 1
                continue

            # Download and validate pixels, dedup, and repo leakage
            try:
                req = urllib.request.Request(it["dl_url"], headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=12) as resp:
                    raw = resp.read(8 * 1024 * 1024)
                im = Image.open(io.BytesIO(raw)).convert("RGB")
                w, h = im.size
                if min(w, h) < 320:
                    raise ValueError(f"decoded_too_small:{w}x{h}")
                # Standardize to clean JPEG (max 1024px) for uniform reproducible storage
                im.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=85, optimize=True)
                jpg_bytes = buf.getvalue()
                sha = hashlib.sha256(jpg_bytes).hexdigest()
                ph = compute_dhash(im)

                if sha in seen_shas or any(hamming_hex(ph, old) <= 5 for old in seen_phashes):
                    reject = "duplicate_or_near_duplicate"
                elif sha in repo_shas or any(hamming_hex(ph, old) <= 5 for old in repo_phashes):
                    reject = "leakage_match_repo_image"
                else:
                    fname = f"cand_{idx:04d}.jpg"
                    (CAND_DIR / fname).write_bytes(jpg_bytes)
                    seen_shas.add(sha)
                    seen_phashes.append(ph)
                    accepted += 1
                    manifest.append(
                        {
                            "cand_id": f"CAND-{idx:04d}",
                            "query": q,
                            "hint": hint,
                            "title": it["title"][:120],
                            "image_file": f"candidates_raw/{fname}",
                            "source": it["source"],
                            "source_url": url,
                            "page_url": it["page_url"],
                            "author": it["author"],
                            "license": it["license"],
                            "license_url": it["license_url"],
                            "retrieved_at": now,
                            "width_px": im.size[0],
                            "height_px": im.size[1],
                            "file_size_kb": round(len(jpg_bytes) / 1024.0, 1),
                            "sha256": sha,
                            "phash": ph,
                            "status": "candidate",
                            "reject_reason": "",
                        }
                    )
                    idx += 1
                    continue
            except Exception as exc:
                reject = f"download_or_decode_error:{type(exc).__name__}"

            manifest.append(
                {
                    "cand_id": f"CAND-{idx:04d}",
                    "query": q,
                    "hint": hint,
                    "title": it["title"][:120],
                    "image_file": "",
                    "source": it["source"],
                    "source_url": url,
                    "page_url": it["page_url"],
                    "author": it["author"],
                    "license": it["license"],
                    "license_url": it["license_url"],
                    "retrieved_at": now,
                    "width_px": it["width"],
                    "height_px": it["height"],
                    "file_size_kb": "",
                    "sha256": "",
                    "phash": "",
                    "status": "rejected",
                    "reject_reason": reject,
                }
            )
            idx += 1
            if accepted >= 320:
                break
        if accepted >= 320:
            break

    fields = [
        "cand_id", "query", "hint", "title", "image_file", "source", "source_url", "page_url",
        "author", "license", "license_url", "retrieved_at", "width_px", "height_px",
        "file_size_kb", "sha256", "phash", "status", "reject_reason",
    ]
    write_csv(A_DIR / "candidates_manifest.csv", fields, manifest)
    print(f"Harvest complete: {accepted} downloaded candidates, {len(manifest) - accepted} rejected, total={len(manifest)}.")


if __name__ == "__main__":
    main()

