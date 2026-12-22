"""The files that ship with the video, made by plain code (no model request): a thumbnail, an attribution manifest
and one deliverables.json that lists everything in the run folder with its check results.

make_thumbnail(video, title, out): a frame from the first seconds of the finished video, darkened, with the title
in big words (3 to 6 words). Faceless: no person is drawn. The title is the topic by default; edit packaging.md for
a better one and re-run to keep the thumbnail in step.
attribution(data): who must be credited, and whether AI-generated clips were used (these carry a SynthID mark and
YouTube asks you to disclose altered or synthetic content).
write_deliverables(run, ...): deliverables.json, the one place that says what is ready.
"""
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from ..motion.theme import font


def clean_title(topic: str, max_words: int = 6) -> str:
    words = topic.replace("?", "").replace("\u2019", "'").split()
    return " ".join(words[:max_words]).upper() or "UNTITLED"


def _frame(video: Path, at: float, out: Path) -> bool:
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1", str(out)]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    except Exception:
        return False
    return out.exists() and out.stat().st_size > 0


def _designed(size) -> Image.Image:
    """A clean dark background with a soft accent glow: nothing under the words to fight with them."""
    W, H = size
    base = Image.new("RGB", size, (10, 12, 26))
    glow = Image.new("RGB", size, (10, 12, 26))
    gd = ImageDraw.Draw(glow)
    for k in range(40):
        r = int(W * (0.9 - k * 0.02))
        c = (10 + k * 2, 12 + k * 4, 26 + k * 4)
        gd.ellipse([W * 0.2 - r, H * 0.2 - r, W * 0.2 + r, H * 0.2 + r], fill=c)
    return Image.blend(base, glow, 0.9)


def make_thumbnail(video: Path | None, title: str, out: Path, at: float = 1.2, size=(1080, 1920)) -> Path:
    """With a filmed clip behind the first seconds, that frame is used; graphics are too busy under big words, so the
    default is the clean designed background."""
    tmp = out.with_suffix(".frame.png")
    if video is not None and _frame(video, at, tmp):
        base = Image.open(tmp).convert("RGB").resize(size)
        tmp.unlink(missing_ok=True)
    else:
        base = _designed(size)
    img = Image.alpha_composite(base.convert("RGBA"), Image.new("RGBA", size, (0, 0, 0, 90 if video is not None else 0)))
    W, H = size
    d = ImageDraw.Draw(img)
    words, lines, cur, sz = title.split(), [], "", int(W * 0.13)
    f = font(sz, face="display")
    for w in words:                 # wrap to the safe width, shrink if one word is too wide
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= W * 0.84:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    while max((d.textlength(x, font=f) for x in lines), default=0) > W * 0.88 and sz > 40:
        sz -= 6
        f = font(sz, face="display")
    lh = int(sz * 1.12)
    y = int(H * 0.40) - lh * len(lines) // 2
    for i, line in enumerate(lines):
        x = (W - d.textlength(line, font=f)) // 2
        d.text((x + 4, y + 4), line, font=f, fill=(0, 0, 0, 200))
        d.text((x, y), line, font=f, fill=(255, 214, 64, 255) if i == len(lines) - 1 else (255, 255, 255, 255))
        y += lh
    img.convert("RGB").save(out)
    return out


def attribution(data: dict, images: list | None = None) -> dict:
    stock, ai, seen = [], [], set()
    for s in data["scenes"]:
        for c in (s.get("clip"), s.get("bg")):
            if not c or not c.get("credit") or not Path(c["file"]).exists():
                continue
            if str(c.get("id", "")).startswith("gen") or "AI-generated" in c["credit"]:
                ai.append({"scene": s["number"], "credit": c["credit"]})
            elif c["credit"] not in seen:
                seen.add(c["credit"])
                stock.append(c["credit"])
    return {"stock_credits": stock, "images": [{k: i.get(k) for k in ("title", "author", "license", "source", "page", "query")}
                                              for i in (images or [])], "ai_generated_clips": ai,
            "disclose_synthetic": bool(ai),
            "note": "Stock credits go in the description. AI clips carry a SynthID mark: tick the synthetic-content "
                    "disclosure when you upload." if ai else "Stock credits go in the description. No AI-generated clips."}


def write_deliverables(run: Path, video: Path, data: dict, qc: dict | None, title: str, preview: bool) -> dict:
    first = data["scenes"][0] if data["scenes"] else {}
    filmed = bool(first.get("clip") and first["clip"].get("file") and Path(first["clip"]["file"]).exists())
    thumb = make_thumbnail(video if filmed else None, title, run / "thumbnail.png")
    imgs = json.loads((run / "images.json").read_text(encoding="utf-8")) if (run / "images.json").exists() else []
    attr = attribution(data, imgs)
    (run / "attribution.json").write_text(json.dumps(attr, indent=2, ensure_ascii=False), encoding="utf-8")
    names = {"video": video.name if video.parent == run / "video" else str(video),
             "captions": "captions.ass", "thumbnail": thumb.name, "title_and_description": "packaging.md",
             "attribution": "attribution.json", "images": "images.json", "qc": "qc.json", "coverage": "coverage.json", "plan": "video_plan.md"}
    files = {k: v for k, v in names.items() if k == "video" or (run / v).exists()}
    out = {"ready_to_upload": bool(qc and qc.get("passed")) and not preview,
           "preview_only": preview, "qc_passed": bool(qc and qc.get("passed")),
           "qc_issues": list(qc.get("issues", [])) if qc else ["QC did not run"],
           "disclose_synthetic": attr["disclose_synthetic"], "files": files}
    (run / "deliverables.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out