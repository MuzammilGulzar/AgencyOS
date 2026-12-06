import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import ImageDraw

from .templates import TEMPLATES
from .theme import THEMES
from .utils import Background, Ctx

SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080)}


def render_scene(template, params, duration, aspect, out_path, theme="neon", fps=30, preview=False):
    """Draw one animated scene and encode it to an MP4. preview=True renders at half size, ~4x faster."""
    W, H = SIZES[aspect]
    if preview:
        W, H = W // 2, H // 2
    ctx = Ctx(W, H, THEMES[theme])
    bg = Background((W, H), ctx.theme)
    draw_fn = TEMPLATES[template]

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        speed = min(3.0, max(1.0, 2.2 / duration))  # squeeze animations into very short scenes
        for i in range(int(round(duration * fps))):
            t = i / fps * speed
            img = bg.frame(t)
            draw_fn(img, ImageDraw.Draw(img), t, duration * speed, params, ctx)
            proc.stdin.write(img.tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode("utf-8", "ignore")
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {err[-500:]}")
    return out_path