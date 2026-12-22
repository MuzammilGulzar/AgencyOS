"""Turn a reference video into a small study kit you can upload (a few hundred KB instead of a whole video).

Run from the backend folder:
    python tools/ref_sheet.py "C:\\path\\to\\video.mp4"  [name]

Writes refs/<name>/ with:
    sheet_1.png ...   one frame from the middle of every shot, with its time, in reading order
    shots.json        every cut time, shot lengths, average shot length, shots per minute
    audio.json        loudness every second (shows where music/voice/effects rise and fall)
Study only: the kit is for learning pace, structure and visual vocabulary, never for copying a channel's pictures or words.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw

FF = imageio_ffmpeg.get_ffmpeg_exe()


def run(args):
    return subprocess.run([FF, "-hide_banner", *args], capture_output=True, text=True)


def duration(path):
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", run(["-i", str(path)]).stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


def cuts(path, thr=0.30):
    r = run(["-i", str(path), "-vf", f"select='gt(scene,{thr})',showinfo", "-an", "-f", "null", "-"])
    return [float(x) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]


def loudness(path, dur):
    r = run(["-i", str(path), "-vn", "-af", "astats=metadata=1:reset=44100,ametadata=print:key=lavfi.astats.Overall.RMS_level",
             "-f", "null", "-"])
    vals = [float(x) if x not in ("-inf", "inf") else -90.0
            for x in re.findall(r"RMS_level=(-?[\d.]+|-inf)", r.stderr)]
    return [round(v, 1) for v in vals[: int(dur) + 1]]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    name = sys.argv[2] if len(sys.argv) > 2 else re.sub(r"[^A-Za-z0-9_-]+", "_", src.stem)[:40]
    out = Path("refs") / name
    out.mkdir(parents=True, exist_ok=True)
    dur = duration(src)
    cs = [0.0] + [c for c in cuts(src) if c > 0.2] + [dur]
    if len(cs) < 6:      # slow fades or very few cuts: lower the bar, then fall back to one frame every 2 seconds
        cs = [0.0] + [c for c in cuts(src, 0.12) if c > 0.2] + [dur]
    if len(cs) < 6:
        cs = [float(x) for x in range(0, int(dur), 2)] + [dur]
    cs = sorted(set(round(c, 2) for c in cs))
    shots = [{"start": a, "end": b, "len": round(b - a, 2)} for a, b in zip(cs, cs[1:]) if b - a > 0.15]
    lens = [s["len"] for s in shots]
    (out / "shots.json").write_text(json.dumps({
        "file": src.name, "duration_sec": round(dur, 1), "shots": len(shots),
        "avg_shot_sec": round(sum(lens) / max(len(lens), 1), 2), "shots_per_minute": round(len(shots) / dur * 60, 1),
        "longest_shot_sec": max(lens, default=0), "cuts": shots}, indent=1))
    (out / "audio.json").write_text(json.dumps({"rms_db_per_second": loudness(src, dur)}))
    tiles = []
    frames = out / "_frames"
    frames.mkdir(exist_ok=True)
    for i, s in enumerate(shots[:120]):
        t = (s["start"] + s["end"]) / 2
        f = frames / f"{i:03d}.jpg"
        run(["-y", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1", "-vf", "scale=270:-2", "-q:v", "4", str(f)])
        if f.exists():
            tiles.append((s, Image.open(f).convert("RGB")))
    per, cols = 18, 6
    for k in range(0, len(tiles), per):
        chunk = tiles[k:k + per]
        w, h = chunk[0][1].size
        rows = -(-len(chunk) // cols)
        sheet = Image.new("RGB", (cols * w, rows * (h + 22)), (18, 18, 22))
        d = ImageDraw.Draw(sheet)
        for j, (s, im) in enumerate(chunk):
            x, y = (j % cols) * w, (j // cols) * (h + 22)
            sheet.paste(im, (x, y + 22))
            d.text((x + 4, y + 4), f"#{k + j + 1}  {s['start']:.1f}s  ({s['len']:.1f}s)", fill=(255, 220, 80))
        sheet.save(out / f"sheet_{k // per + 1}.png")
    for f in frames.glob("*.jpg"):
        f.unlink()
    frames.rmdir()
    print(f"{name}: {len(shots)} shots, average {sum(lens) / max(len(lens), 1):.1f}s, "
          f"{len(shots) / dur * 60:.0f} shots/min -> {out}")
    print("Upload the PNG sheets and shots.json from that folder (not the video), plus a few lines on what you like.")


if __name__ == "__main__":
    main()