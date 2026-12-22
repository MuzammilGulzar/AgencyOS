"""Review a finished run: text report + contact sheet.

Usage (from backend/):
    python -m tools.review "What is random forest and how does it work?"
    python -m tools.review what_is_random_forest_and_how_does_it_work

Accepts the topic or the run-folder slug. Writes into the run folder:
    review.txt         numbers to judge the video by
    review_sheet.png   one frame per scene with its visual type
"""
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

RUNS = Path("production/runs")
TEXT_VISUALS = {"title_card", "bullet_reveal", "cta_card"}
YEAR = re.compile(r"^(1[5-9]|20)\d\d$")


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def find_run(arg: str) -> Path:
    for name in (arg, slugify(arg)):
        p = RUNS / name
        if p.is_dir():
            return p
    # slugs may be truncated: fall back to a prefix match
    s = slugify(arg)
    for p in sorted(RUNS.glob("*")):
        if p.is_dir() and (p.name.startswith(s[:40]) or s.startswith(p.name[:40])):
            return p
    sys.exit(f"No run folder for {arg!r}. Folders: {[p.name for p in RUNS.glob('*')]}")


def visual_of(scene: dict) -> str:
    if scene.get("clip"):
        return "stock"
    g = scene.get("graphic") or {}
    return (g.get("spec") or {}).get("template") or "none"


def video_path(run: Path) -> Path:
    for n in ("final.mp4", "preview.mp4"):
        p = run / "video" / n
        if p.exists():
            return p
    sys.exit(f"No video in {run / 'video'}")


def video_seconds(path: Path) -> float:
    out = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", str(path)],
                         capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0


def grab(video: Path, t: float, out: Path, width: int = 270) -> bool:
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-ss", f"{t:.2f}", "-i", str(video),
           "-frames:v", "1", "-vf", f"scale={width}:-2", str(out)]
    subprocess.run(cmd, capture_output=True)
    return out.exists()


def report(scenes: list[dict], total: float) -> list[str]:
    kinds = [visual_of(s) for s in scenes]
    n = len(kinds)
    counts = Counter(kinds)
    text = sum(counts[k] for k in TEXT_VISUALS)
    lines = [f"scenes: {n}   total narration: {total:.1f}s",
             f"text cards: {text}/{n} ({100 * text // max(n, 1)}%)   footage: {counts['stock']}/{n}",
             "mix: " + ", ".join(f"{k} {v}" for k, v in counts.most_common()), ""]
    repeats = [i + 1 for i in range(1, n) if kinds[i] == kinds[i - 1]]
    if repeats:
        lines.append(f"same visual as previous scene: {repeats}")
    for s in scenes:
        spec = (s.get("graphic") or {}).get("spec") or {}
        if spec.get("template") == "big_number":
            a, b = spec.get("number_start", 0), spec.get("number_end", 0)
            if YEAR.match(str(int(b))):
                lines.append(f"scene {s['number']}: big_number shows the year {int(b)}"
                             " (should appear static, not counting: check this frame)")
    short = [s["number"] for s in scenes if s.get("duration_sec", 9) < 2.0]
    if short:
        lines.append(f"scenes under 2s: {short}")
    lines += ["", "scene | start | dur   | visual         | title"]
    for s, k in zip(scenes, kinds):
        lines.append(f"{s['number']:>5} | {s.get('start_sec', 0):>5.1f} | "
                     f"{s.get('duration_sec', 0):>4.1f}s | {k:<14} | {s.get('title', '')}")
    return lines


def sheet(run: Path, scenes: list[dict], total: float) -> Path:
    video = video_path(run)
    vlen = video_seconds(video) or total
    tmp = run / "_frames"
    tmp.mkdir(exist_ok=True)
    cols, pad, label_h = 4, 8, 34
    tiles = []
    for s in scenes:
        mid = (s.get("start_sec", 0) + s.get("duration_sec", 0) * 0.8) * (vlen / total)  # near the end: animations done
        f = tmp / f"{s['number']:02d}.png"
        im = Image.open(f).convert("RGB") if grab(video, min(mid, vlen - 0.1), f) \
            else Image.new("RGB", (270, 480), "black")
        tiles.append((s, im))
    w, h = tiles[0][1].size
    rows = -(-len(tiles) // cols)
    canvas = Image.new("RGB", (cols * (w + pad) + pad, rows * (h + label_h + pad) + pad), (24, 24, 28))
    d = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()
    for i, (s, im) in enumerate(tiles):
        x = pad + (i % cols) * (w + pad)
        y = pad + (i // cols) * (h + label_h + pad)
        canvas.paste(im, (x, y + label_h))
        d.text((x + 2, y + 2), f"{s['number']}. {visual_of(s)}", fill=(255, 220, 90), font=font)
        d.text((x + 2, y + 16), (s.get("title") or "")[:34], fill=(200, 200, 200), font=font)
    out = run / "review_sheet.png"
    canvas.save(out)
    for f in tmp.glob("*.png"):
        f.unlink()
    tmp.rmdir()
    return out


def main(arg: str) -> None:
    run = find_run(arg)
    f = run / "scenes.json"
    if not f.exists():
        sys.exit(f"{f} missing: the run did not finish assembling.")
    data = json.loads(f.read_text(encoding="utf-8"))
    scenes = data["scenes"]
    total = data.get("total_sec") or scenes[-1].get("end_sec", 1)
    lines = report(scenes, total)
    (run / "review.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    try:
        print("\ncontact sheet ->", sheet(run, scenes, total))
    except SystemExit as e:
        print("\n(no contact sheet)", e)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit('usage: python -m tools.review "<topic or slug>"')
    main(" ".join(sys.argv[1:]))