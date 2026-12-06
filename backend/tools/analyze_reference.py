import re
import statistics
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

FF = imageio_ffmpeg.get_ffmpeg_exe()


def ff(*args) -> str:
    return subprocess.run([FF, "-hide_banner", *args], capture_output=True, text=True).stderr


def main(path: str, threshold: float = 0.3) -> None:
    info = ff("-i", path)
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    seconds = int(dur[1]) * 3600 + int(dur[2]) * 60 + float(dur[3])
    size = re.search(r", (\d{3,5})x(\d{3,5})", info)
    fps = re.search(r"(\d+(?:\.\d+)?) fps", info)

    log = ff("-i", path, "-vf", f"select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-")
    cuts = [float(t) for t in re.findall(r"pts_time:([\d.]+)", log)]
    edges = [0.0] + cuts + [seconds]
    shots = [b - a for a, b in zip(edges, edges[1:])]

    name = Path(path).stem
    out_dir = Path("production/reference")
    out_dir.mkdir(parents=True, exist_ok=True)
    sheet = out_dir / f"{name}_sheet.png"  # one frame every 2 seconds
    ff("-y", "-i", path, "-vf", "fps=1/2,scale=270:-1,tile=6x5", "-frames:v", "1", str(sheet))

    colors = []
    if sheet.exists():
        im = Image.open(sheet).convert("RGB").resize((240, 240)).quantize(colors=8)
        pal = im.getpalette()
        for count, idx in sorted(im.getcolors(), reverse=True):
            r, g, b = pal[idx * 3: idx * 3 + 3]
            if r + g + b > 60:  # skip the black padding
                colors.append(f"#{r:02x}{g:02x}{b:02x}")

    lines = [
        f"File: {name}",
        f"Length: {seconds:.1f}s | Size: {size[1]}x{size[2] if size else '?'}" if size else f"Length: {seconds:.1f}s",
        f"Frame rate: {fps[1] if fps else '?'}",
        f"Cuts detected: {len(cuts)} (threshold {threshold})",
        f"Average shot length: {statistics.mean(shots):.2f}s | median: {statistics.median(shots):.2f}s",
        f"Shortest: {min(shots):.2f}s | Longest: {max(shots):.2f}s",
        f"Cuts in first 3 seconds: {sum(1 for c in cuts if c < 3)}",
        f"Cut times: {', '.join(f'{c:.1f}' for c in cuts[:40])}",
        f"Dominant colours: {', '.join(colors[:6])}",
        f"Contact sheet: {sheet}",
    ]
    report = "\n".join(lines)
    (out_dir / f"{name}_report.txt").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.3)