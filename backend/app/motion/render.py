import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw

from .templates import TEMPLATES
from .theme import THEMES
from .utils import Background, Backdrop, Ctx

SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080)}


def _push(img, t, duration):
    """A quick punch-in at the start of every scene, then a slow drift: the picture is never still."""
    k = min(t / 0.35, 1.0)
    zoom = 1.0 + 0.07 * (1 - k) ** 3 + 0.03 * min(t / max(duration, 0.1), 1.0)
    if zoom <= 1.001:
        return img
    W, H = img.size
    w, h = int(W / zoom), int(H / zoom)
    x, y = (W - w) // 2, (H - h) // 2
    return img.resize((W, H), Image.BILINEAR, box=(x, y, x + w, y + h))


def _camera(img, t, duration, cam):
    """The cinematographer's move: a quick punch-in at the start, then push, pull or pan across the scene."""
    k = min(t / 0.3, 1.0)
    prog = min(t / max(duration, 0.1), 1.0)
    punch = 0.05 * (1 - k) ** 3
    if cam == "pull_out":
        zoom, px, py = 1.09 - 0.07 * prog, 0.0, 0.0
    elif cam in ("pan_left", "pan_right"):
        zoom, px, py = 1.08, (0.5 - prog) * (1 if cam == "pan_left" else -1), 0.0
    elif cam in ("tilt_up", "tilt_down"):
        zoom, px, py = 1.08, 0.0, (0.5 - prog) * (1 if cam == "tilt_up" else -1)
    elif cam == "static":
        zoom, px, py = 1.0, 0.0, 0.0
    else:  # push_in
        zoom, px, py = 1.0 + 0.07 * prog, 0.0, 0.0
    zoom += punch
    if zoom <= 1.001:
        return img
    W, H = img.size
    w, h = int(W / zoom), int(H / zoom)
    x = int((W - w) / 2 + px * (W - w))
    y = int((H - h) / 2 + py * (H - h))
    x, y = max(0, min(W - w, x)), max(0, min(H - h, y))
    return img.resize((W, H), Image.BILINEAR, box=(x, y, x + w, y + h))


def _chrome(img, p, ctx):
    """The step chip (which part of the story we are in) and a thin progress bar, drawn after the camera move so they
    stay still. Both come from the references: the viewer always knows where they are."""
    chip, prog = (p.get("chip") or ""), p.get("progress")
    if not chip and prog is None:
        return
    from .theme import font
    from .utils import text_w
    d = ImageDraw.Draw(img)
    th, u, W, H = ctx.theme, ctx.u, ctx.W, ctx.H
    if prog is not None:
        x0, w, y, h = ctx.margin, ctx.col, int(H * 0.052), max(3, int(8 * u))
        d.rounded_rectangle([x0, y, x0 + w, y + h], radius=h // 2, fill=tuple(int(v * 0.8) for v in th["panel"]))
        d.rounded_rectangle([x0, y, x0 + max(h, int(w * min(max(prog, 0), 1))), y + h], radius=h // 2, fill=th["accent"])
    if chip:
        f = font(max(20, int(34 * u)), face="body_bold")
        txt = chip.upper()
        while text_w(d, txt, f) > ctx.col - int(60 * u) and len(txt) > 6:
            txt = txt[:-2].rstrip() + "…"
        tw = text_w(d, txt, f)
        pw, ph = tw + int(48 * u), int(58 * u)
        x, y = (W - pw) // 2, int(H * 0.078)
        d.rounded_rectangle([x, y, x + pw, y + ph], radius=ph // 2, fill=th["accent"])
        d.text((x + int(24 * u), y + int(11 * u)), txt, font=f, fill=(12, 16, 28))


def render_scene(template, params, duration, aspect, out_path, theme="neon", fps=30, preview=False):
    """Draw one animated scene and encode it to an MP4. preview=True renders at half size, ~4x faster."""
    W, H = SIZES[aspect]
    if preview:
        W, H = W // 2, H // 2
    ctx = Ctx(W, H, THEMES[theme])
    bgp = params.get("bg") or None
    bg = None
    if bgp:
        try:
            bg = Backdrop((W, H), ctx.theme, bgp["file"], bgp.get("start", 0.0), bgp.get("dim", 0.5))
        except Exception as e:  # a bad clip must never cost the scene: use the plain background
            print(f"  note: backdrop failed ({e}); using the plain background", flush=True)
    if bg is None:
        bg = Background((W, H), ctx.theme, params.get("bg_variant", 0))
    cam = params.get("cam") or "push_in"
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
        if speed > 1:  # cue times are in real seconds, so they speed up with everything else
            params = {**params, **{k: [c * speed for c in params.get(k) or []] for k in ("cues", "cues2")}}
        carry = int(params.get("carry") or 0)
        if carry:   # elements carried over from the scene before are already on screen: no re-animation
            for k in ("cues",):
                cs = list(params.get(k) or [])
                cs = cs + [0.0] * (carry - len(cs))
                params = {**params, k: [-3.0] * carry + cs[carry:]}
        for i in range(int(round(duration * fps))):
            t = i / fps * speed
            img = bg.frame(t)
            draw_fn(img, ImageDraw.Draw(img), t, duration * speed, params, ctx)
            img = _camera(img, i / fps, duration, cam)
            _chrome(img, params, ctx)
            proc.stdin.write(img.tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass
    finally:
        if hasattr(bg, "close"):
            bg.close()
    err = proc.stderr.read().decode("utf-8", "ignore")
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {err[-500:]}")
    return out_path