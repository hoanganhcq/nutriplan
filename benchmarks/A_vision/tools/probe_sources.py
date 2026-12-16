"""Probe Wikimedia Commons & Openverse metadata for CC-licensed Vietnamese meal photos."""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = "NutriPlanBenchmark/1.0 (INT2041 academic project; non-commercial)"
ALLOWED_LICENSES = {"cc0", "pdm", "by", "by-sa", "cc-by", "cc-by-sa", "cc-zero", "public domain"}

QUERIES = [
    "Vietnamese meal",
    "Vietnamese food tray",
    "mâm cơm",
    "cơm bình dân",
    "cơm tấm",
    "bún chả nem",
    "bún đậu",
    "bánh xèo",
    "bánh cuốn",
    "gỏi cuốn",
    "phở bò",
    "bún bò Huế",
    "bún riêu",
    "hủ tiếu",
    "bánh mì",
    "bánh canh",
    "bánh khọt",
    "chả giò",
    "cá kho",
    "canh chua",
    "bò kho",
    "lẩu Việt Nam",
    "xôi",
    "bánh chưng",
]


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.loads(r.read().decode("utf-8"))


def probe_wikimedia(query: str, limit: int = 20) -> list[dict]:
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"{query} filetype:bitmap",
            "gsrnamespace": 6,
            "gsrlimit": limit,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 640,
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
        if ii.get("mime") not in ("image/jpeg", "image/png"):
            continue
        if (ii.get("width") or 0) < 320 or (ii.get("height") or 0) < 320:
            continue
        meta = ii.get("extmetadata") or {}
        lic = ((meta.get("LicenseShortName") or {}).get("value") or "").lower()
        if not any(k in lic for k in ("cc by", "cc-by", "cc0", "public domain", "cc zero")):
            continue
        out.append(
            {
                "source": "wikimedia",
                "title": p.get("title", ""),
                "url": ii.get("url", ""),
                "thumb_url": ii.get("thumburl", ""),
                "page_url": ii.get("descriptionurl", ""),
                "license": (meta.get("LicenseShortName") or {}).get("value", ""),
                "license_url": (meta.get("LicenseUrl") or {}).get("value", ""),
                "author": (meta.get("Artist") or {}).get("value", "")[:120],
                "width": ii.get("width", 0),
                "height": ii.get("height", 0),
            }
        )
    return out


def probe_openverse(query: str, limit: int = 20) -> list[dict]:
    params = urllib.parse.urlencode(
        {
            "q": query,
            "license": "cc0,pdm,by,by-sa",
            "page_size": limit,
        }
    )
    data = fetch_json(f"https://api.openverse.org/v1/images/?{params}")
    out = []
    for item in data.get("results") or ():
        w = item.get("width") or 0
        h = item.get("height") or 0
        if w < 320 or h < 320:
            continue
        out.append(
            {
                "source": f"openverse:{item.get('source', '')}",
                "title": item.get("title") or "",
                "url": item.get("url") or "",
                "thumb_url": item.get("thumbnail") or "",
                "page_url": item.get("foreign_landing_url") or "",
                "license": f"CC-{item.get('license', '').upper()} {item.get('license_version', '')}".strip(),
                "license_url": item.get("license_url") or "",
                "author": (item.get("creator") or "")[:120],
                "width": w,
                "height": h,
            }
        )
    return out


def main() -> None:
    seen: set[str] = set()
    wm_total = 0
    ov_total = 0
    samples = []
    for q in QUERIES[:10]:
        try:
            r1 = probe_wikimedia(q, 15)
            for x in r1:
                if x["url"] not in seen:
                    seen.add(x["url"])
                    wm_total += 1
                    if len(samples) < 15:
                        samples.append((q, x["source"], x["license"], x["title"][:60]))
        except Exception as e:
            print(f"WM err {q}: {e}")
        time.sleep(0.25)
        try:
            r2 = probe_openverse(q, 15)
            for x in r2:
                if x["url"] not in seen:
                    seen.add(x["url"])
                    ov_total += 1
                    if len(samples) < 15:
                        samples.append((q, x["source"], x["license"], x["title"][:60]))
        except Exception as e:
            print(f"OV err {q}: {e}")
        time.sleep(0.35)
    print(f"Quick probe (10 queries): Wikimedia={wm_total}, Openverse={ov_total}, Unique={len(seen)}")
    for s in samples:
        print(" ", s)


if __name__ == "__main__":
    main()

