"""Wave 4 targeted CC-licensed Vietnamese + high-yield 2-dish meal harvester.

Uses Wikimedia Commons Vietnamese diacritic queries + Openverse pages 2-4 on proven high-yield
2-dish combos strictly covering NutriPlan's 57 supported Vision classes.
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

UA = "NutriPlanBenchmark/1.4 (INT2041 academic project; contact: uet-group10)"

WIKI_VI_PLANS = [
    ("Bánh xèo rau", "Banh xeo+Rau"),
    ("Bánh khọt rau", "Banh khot+Rau"),
    ("Bánh cuốn chả", "Banh cuon+Cha"),
    ("Bánh mì bò kho", "Banh mi+Bo kho"),
    ("Bún chả Hà Nội", "Bun+Bun cha"),
    ("Bún bò Huế rau", "Bun bo Hue+Rau"),
    ("Bún riêu rau", "Bun rieu+Rau"),
    ("Cơm tấm canh", "Com tam+Canh"),
    ("Cơm gà canh", "Com+Thit ga/Canh"),
    ("Phở gỏi cuốn", "Pho+Goi cuon"),
    ("Phở rau sống", "Pho+Rau"),
    ("Gỏi cuốn chả giò", "Goi cuon+Cha gio"),
    ("Chả giò rau", "Cha gio+Rau"),
    ("Bánh chưng giò", "Banh chung+Cha"),
    ("Xôi gà", "Xoi+Thit ga"),
    ("Hủ tiếu rau", "Hu tieu+Rau"),
    ("Mì Quảng bánh tráng", "Mi Quang+Banh trang"),
    ("Bún thịt nướng", "Bun+Thit nuong"),
    ("Cá kho cơm", "Ca+Com"),
    ("Thịt kho cơm", "Thit kho+Com"),
    ("Canh chua cơm", "Canh+Com"),
    ("Heo quay bánh hỏi", "Heo quay+Bun"),
    ("Ốc luộc chanh", "Oc+Chanh"),
    ("Lẩu rau", "Lau+Rau"),
]

OPENVERSE_PAGED = [
    ("vietnamese pho spring rolls", "Pho+Goi cuon", 2),
    ("vietnamese banh xeo", "Banh xeo+Rau", 1),
    ("vietnamese banh xeo", "Banh xeo+Rau", 2),
    ("vietnamese banh cuon", "Banh cuon+Cha", 1),
    ("vietnamese banh cuon", "Banh cuon+Cha", 2),
    ("vietnamese bun cha", "Bun+Bun cha", 1),
    ("vietnamese bun cha", "Bun+Bun cha", 2),
    ("vietnamese bo kho", "Bo kho+Banh mi", 1),
    ("vietnamese com tam", "Com tam+Canh", 2),
    ("vietnamese goi cuon", "Goi cuon+Rau", 1),
    ("vietnamese cha gio", "Cha gio+Rau", 1),
    ("fish and chips", "Ca+Khoai tay chien", 1),
    ("fish and chips", "Ca+Khoai tay chien", 2),
    ("fish and chips", "Ca+Khoai tay chien", 3),
    ("chicken wings fries", "Thit ga+Khoai tay chien", 1),
    ("chicken wings fries", "Thit ga+Khoai tay chien", 2),
    ("fried chicken fries", "Thit ga+Khoai tay chien", 2),
    ("soup and baguette", "Canh+Banh mi", 1),
    ("soup and bread", "Canh+Banh mi", 2),
    ("hamburger fries", "Hamburger+Khoai tay chien", 2),
    ("hamburger fries", "Hamburger+Khoai tay chien", 3),
    ("cheeseburger fries", "Hamburger+Khoai tay chien", 2),
    ("cheeseburger fries", "Hamburger+Khoai tay chien", 3),
    ("burger and chips", "Hamburger+Khoai tay chien", 2),
]

REJECT_TITLE_RE = re.compile(
    r"(airline|airport|museum|flag|map|logo|icon|diagram|cartoon|drawing|poster|menu|portrait|selfie|wedding|sign|building|restaurant|shop|store|stall|crowd|people|eating|flower|tree|garden|market|vendor|supermarket|grocery|farm|art|painting|vector|clipart|recipe|bento|pizza|kebab|ravioli|quiche|sandwich)",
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


def fetch_bytes(url: str, timeout: float = 14.0) -> bytes | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception:
        return None


def search_openverse(query: str, page: int = 1, per_page: int = 12) -> list[dict]:
    params = urllib.parse.urlencode({
        "q": query, "license_type": "commercial,modification",
        "page": page, "page_size": per_page, "mature": "false",
    })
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


def search_wikimedia(query: str, limit: int = 12) -> list[dict]:
    params = urllib.parse.urlencode({
        "action": "query", "generator": "search", "gsrnamespace": "6",
        "gsrsearch": f"{query} filetype:bitmap", "gsrlimit": str(limit),
        "prop": "imageinfo", "iiprop": "url|extmetadata|mime|size",
        "iiurlwidth": "1024", "format": "json",
    })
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
        out.append({
            "title": p.get("title") or query,
            "source": "wikimedia",
            "source_url": info.get("thumburl") or info.get("url") or "",
            "page_url": info.get("descriptionurl") or "",
            "author": author[:120],
            "license": lic,
            "license_url": lic_url,
        })
    return out


def main() -> int:
    existing = read_csv(MANIFEST)
    seen_urls = {r["source_url"] for r in existing if r.get("source_url")}
    seen_shas = {r["sha256"] for r in existing if r.get("sha256")}
    seen_phashes = [r["phash"] for r in existing if r.get("phash") and len(r["phash"]) == 16]
    # Also include repo images for leakage check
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
    target_new = 260
    fields = list(existing[0].keys())

    def ingest(query: str, hint: str, items: list[dict], cap: int = 8):
        nonlocal next_num, added
        per_q = 0
        for item in items:
            if added >= target_new or per_q >= cap:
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
                        continue
                    ph = compute_dhash(im)
                    if any(hamming_hex(ph, p) <= 6 for p in seen_phashes):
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

    for q, hint in WIKI_VI_PLANS:
        if added >= target_new:
            break
        ingest(q, hint, search_wikimedia(q, limit=12), cap=7)
        time.sleep(0.15)

    for q, hint, pg in OPENVERSE_PAGED:
        if added >= target_new:
            break
        ingest(q, hint, search_openverse(q, page=pg, per_page=12), cap=8)
        time.sleep(0.15)

    print(f"Wave 4 complete: +{added} new candidates, total rows={len(existing)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

