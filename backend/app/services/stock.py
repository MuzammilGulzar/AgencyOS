import json
import os
import re
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

CACHE_DIR = Path("production/cache")
CACHE_TTL = 24 * 3600  # Pixabay requires caching for 24 hours


def provider() -> str:
    choice = os.getenv("STOCK_PROVIDER", "").lower()
    if choice in ("pexels", "pixabay"):
        return choice
    if os.getenv("PEXELS_API_KEY"):
        return "pexels"
    if os.getenv("PIXABAY_API_KEY"):
        return "pixabay"
    raise RuntimeError("Set PEXELS_API_KEY or PIXABAY_API_KEY in backend/.env")


def _cached_get(name: str, url: str, **kwargs) -> dict:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / (re.sub(r"[^a-z0-9]+", "_", name.lower())[:120] + ".json")
    if path.exists() and time.time() - path.stat().st_mtime < CACHE_TTL:
        return json.loads(path.read_text(encoding="utf-8"))
    r = requests.get(url, timeout=30, **kwargs)
    r.raise_for_status()
    data = r.json()
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def _pick_file(files: list[dict], sides: tuple = (1080, 720)) -> dict | None:
    """Prefer a 1080p-class file, then 720p, else the largest. Smaller is faster to download."""
    files = [f for f in files if f.get("width") and f.get("height") and f.get("link")]
    for min_side in sides:
        good = [f for f in files if min(f["width"], f["height"]) >= min_side]
        if good:
            return min(good, key=lambda f: f["width"] * f["height"])
    return max(files, key=lambda f: f["width"] * f["height"]) if files else None


def _slug_tags(page_url: str) -> str:
    """'.../video/a-woman-using-a-laptop-3195394/' -> 'a, woman, using, a, laptop'."""
    slug = [p for p in page_url.split("/") if p][-1:] or [""]
    return ", ".join(w for w in re.sub(r"-\d+$", "", slug[0]).split("-") if w)


def _pexels(query: str, portrait: bool, sides: tuple = (1080, 720)) -> list[dict]:
    params = {"query": query, "per_page": 15}
    if portrait:
        params["orientation"] = "portrait"
    data = _cached_get(
        f"pexels {query} {portrait}",
        "https://api.pexels.com/v1/videos/search",
        headers={"Authorization": os.environ["PEXELS_API_KEY"]},
        params=params,
    )
    clips = []
    for v in data.get("videos", []):
        files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4"]
        best = _pick_file(files, sides)
        if best:
            clips.append(
                {
                    "provider": "pexels",
                    "id": v["id"],
                    "page_url": v.get("url", ""),
                    "duration": v.get("duration", 0),
                    "width": best["width"],
                    "height": best["height"],
                    "download_url": best["link"],
                    "credit": f"Video by {(v.get('user') or {}).get('name', 'unknown')} on Pexels",
                    "tags": _slug_tags(v.get("url", "")),  # Pexels has no tags; its page address is descriptive
                    "thumb": v.get("image", ""),
                }
            )
    return clips


def _pixabay(query: str, sides: tuple = (1080, 720)) -> list[dict]:
    data = _cached_get(
        f"pixabay {query}",
        "https://pixabay.com/api/videos/",
        params={"key": os.environ["PIXABAY_API_KEY"], "q": query[:100], "per_page": 20},
    )
    clips = []
    for h in data.get("hits", []):
        files = [{**f, "link": f.get("url")} for f in (h.get("videos") or {}).values()]
        best = _pick_file(files, sides)
        if best:
            clips.append(
                {
                    "provider": "pixabay",
                    "id": h["id"],
                    "page_url": h.get("pageURL", ""),
                    "duration": h.get("duration", 0),
                    "width": best["width"],
                    "height": best["height"],
                    "download_url": best["link"],
                    "credit": f"Video by {h.get('user', 'unknown')} on Pixabay",
                    "tags": h.get("tags", ""),
                    "thumb": best.get("thumbnail", ""),
                }
            )
    return clips


def search_clips(query: str, portrait: bool = True, small: bool = False) -> list[dict]:
    """small=True prefers 720p files (for backdrops: half the download on a slow connection)."""
    sides = (720,) if small else (1080, 720)
    clips = _pexels(query, portrait, sides) if provider() == "pexels" else _pixabay(query, sides)
    if portrait:  # vertical clips first; landscape ones get cropped when we assemble
        clips.sort(key=lambda c: c["height"] < c["width"])
    return clips


def download(url: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(1024 * 256):
                f.write(chunk)