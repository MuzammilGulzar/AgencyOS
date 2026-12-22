"""Real pictures for the nouns in a video: "brain" -> an image of a brain, "network" -> an image of a network,
a scientist's name -> that person, only when an openly licensed portrait exists.

find_image(query, cache_dir, person=False) returns {"file", "title", "author", "license", "source", "url"} or None.
Sources, in order: Wikimedia Commons, then Openverse. Only licences that allow reuse with credit are accepted
(public domain, CC0, CC BY, CC BY-SA); NonCommercial and NoDerivatives are refused. Every answer, also "nothing
found", is cached by search term, so a term is fetched once and a repeat run is instant and offline.
For a named person the file title or description must contain every part of the name: a wrong face is worse than
a drawn silhouette.
The network is reached through `_get` only, so tests replace it with fake answers.
"""
import io
import json
import re
from pathlib import Path

import requests
from PIL import Image

UA = {"User-Agent": "FacelessVideoEngine/1.0 (educational explainer videos; contact: owner)"}
OK_LICENSES = ("cc0", "public domain", "pd", "cc by", "cc-by", "cc by-sa", "cc-by-sa", "attribution")
BAD_WORDS = ("nc", "nd", "noncommercial", "no derivatives", "non-commercial")
SKIP_TITLE = ("logo", "icon", "flag of", "map of", "coat of arms", "signature", "stamp", "book cover", "poster")
MIN_SIDE = 300


def _get(url: str, **kw):
    r = requests.get(url, timeout=25, headers=UA, **kw)
    r.raise_for_status()
    return r


def _slug(q: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", q.lower()).strip("_")[:80]


def licence_ok(name: str) -> bool:
    n = (name or "").lower().replace("-", " ")
    if not n or any(re.search(rf"\b{w}\b", n) for w in BAD_WORDS):
        return False
    return any(n.startswith(x.replace("-", " ")) or x in n for x in OK_LICENSES)


def looks_like_person(query: str) -> bool:
    ws = query.split()
    return len(ws) >= 2 and all(w[:1].isupper() for w in ws) and all(re.fullmatch(r"[A-Za-z.'\-]+", w) for w in ws)


def _title_ok(title: str, query: str, person: bool) -> bool:
    t = title.lower()
    if any(x in t for x in SKIP_TITLE):
        return False
    toks = [w.lower().strip(".") for w in query.split() if len(w) > 1]
    return all(w in t for w in toks) if person else True


def _commons(query: str, person: bool) -> list[dict]:
    api = "https://commons.wikimedia.org/w/api.php"
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 10,
              "gsrsearch": f"{query} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
              "iiurlwidth": 800}
    pages = (_get(api, params=params).json().get("query") or {}).get("pages") or {}
    out = []
    for pg in sorted(pages.values(), key=lambda p: p.get("index", 99)):
        info = (pg.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        lic = (meta.get("LicenseShortName") or {}).get("value", "")
        desc = re.sub(r"<[^>]+>", "", (meta.get("ImageDescription") or {}).get("value", ""))
        title = pg.get("title", "") + " " + desc[:200] if person else pg.get("title", "")
        if not licence_ok(lic) or not _title_ok(title, query, person):
            continue
        if min(info.get("width", 0), info.get("height", 0)) < MIN_SIDE:
            continue
        out.append({"url": info.get("thumburl") or info.get("url"), "title": pg.get("title", "").replace("File:", ""),
                    "author": re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip()[:80] or "unknown",
                    "license": lic, "source": "Wikimedia Commons",
                    "page": info.get("descriptionurl", "")})
    return out


def _openverse(query: str, person: bool) -> list[dict]:
    res = _get("https://api.openverse.org/v1/images/", params={"q": query, "page_size": 10, "license_type": "commercial"}).json()
    out = []
    for it in res.get("results") or []:
        lic = f"{it.get('license', '')} {it.get('license_version', '')}".strip()
        title = it.get("title") or ""
        if not licence_ok(lic) or not _title_ok(title, query, person):
            continue
        if min(it.get("width") or 0, it.get("height") or 0) < MIN_SIDE:
            continue
        out.append({"url": it.get("url") or it.get("thumbnail"), "title": it.get("title") or query,
                    "author": it.get("creator") or "unknown", "license": lic.upper(), "source": "Openverse",
                    "page": it.get("foreign_landing_url", "")})
    return out


def _download(url: str, out: Path) -> bool:
    try:
        img = Image.open(io.BytesIO(_get(url).content)).convert("RGB")
    except Exception:
        return False
    if min(img.size) < MIN_SIDE:
        return False
    img.thumbnail((900, 900))
    img.save(out, "PNG")
    return True


def find_image(query: str, cache_dir: Path, person: bool | None = None, log: list | None = None) -> dict | None:
    query = " ".join(query.split())
    if not query:
        return None
    person = looks_like_person(query) if person is None else person
    cache_dir.mkdir(parents=True, exist_ok=True)
    meta_file = cache_dir / (_slug(query) + ".json")
    if meta_file.exists():
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        if meta.get("none"):
            return None
        if Path(meta["file"]).exists():
            return meta
    png = cache_dir / (_slug(query) + ".png")
    for source in (_commons, _openverse):
        try:
            cands = source(query, person)
        except Exception as e:      # slow or blocked network: try the next source, never stop the video
            if log is not None:
                log.append(f"image '{query}': {source.__name__[1:]} unavailable ({type(e).__name__})")
            continue
        for c in cands[:4]:
            if c.get("url") and _download(c["url"], png):
                meta = {**c, "file": str(png), "query": query}
                meta_file.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
                return meta
    if log is not None:
        log.append(f"image '{query}': nothing with an open licence, the drawn icon stays")
    meta_file.write_text(json.dumps({"none": True, "query": query}), encoding="utf-8")
    return None


def credit_line(meta: dict) -> str:
    return f"Image: \"{meta['title']}\" by {meta['author']} ({meta['license']}, {meta['source']})"


def apply_images(moments: list, cache_dir: Path, max_images: int = 6, log: list | None = None) -> list[dict]:
    """Swap the icon of every label that has an image query for the fetched image. The drawn icon stays inside the
    marker as the fallback ("img:<file>|<icon>"). Returns the metadata of every image used (for the credits)."""
    used, seen = [], set()
    for m in moments:
        qs = list(getattr(m, "images", []) or [])
        if not qs or m.form not in ("badge", "transfer", "together", "versus", "steps"):
            continue
        for k, q in enumerate(qs[:len(m.icons)]):
            if not q or str(m.icons[k]).startswith("img:"):
                continue
            if q not in seen and len(seen) >= max_images:
                continue                        # the cap counts different pictures, a carried one is free
            meta = find_image(q, cache_dir, log=log)
            if meta:
                m.icons[k] = f"img:{meta['file']}|{m.icons[k]}"
                if q not in seen:
                    used.append(meta)
                seen.add(q)
    return used