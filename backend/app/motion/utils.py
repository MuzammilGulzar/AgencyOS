import math
from dataclasses import dataclass

import numpy as np
from PIL import ImageDraw, Image

from .theme import TYPE, font


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def ease_out(t):
    return 1 - (1 - clamp(t)) ** 3


def ease_out_expo(t):
    t = clamp(t)
    return 1.0 if t >= 1 else 1 - 2 ** (-10 * t)


def phase(t, start, length):
    """0 before `start`, 1 after start+length, linear in between. Wrap in an ease_* function."""
    return clamp((t - start) / length)


@dataclass
class Ctx:
    W: int
    H: int
    theme: dict

    @property
    def u(self):  # size unit: everything scales with this, so any resolution works
        return min(self.W, self.H) / 1080

    @property
    def mid(self):  # background colour that text fades in from
        return tuple((a + b) // 2 for a, b in zip(self.theme["bg_top"], self.theme["bg_bottom"]))

    @property
    def portrait(self):
        return self.H > self.W

    @property
    def col(self):  # width of the text column; portrait keeps clear of the Reels/Shorts side buttons
        return int(self.W * 0.76) if self.portrait else int(min(self.W * 0.84, 1500 * self.u))

    # Graphics zone: where templates may draw. Portrait leaves the top for the app header and the
    # lower part for captions plus the app's caption/button area. Tune these two numbers if needed.
    @property
    def zone_top(self):
        return int(self.H * (0.13 if self.portrait else 0.09))

    @property
    def zone_bottom(self):
        return int(self.H * (0.62 if self.portrait else 0.76))

    @property
    def zone_h(self):
        return self.zone_bottom - self.zone_top

    @property
    def zone_mid(self):
        return (self.zone_top + self.zone_bottom) // 2

    @property
    def margin(self):
        return (self.W - self.col) // 2


def fade(color, mid, a):
    return tuple(int(lerp(m, c, a)) for m, c in zip(mid, color))


def text_w(d, s, f):
    left, _, right, _ = d.textbbox((0, 0), s, font=f)
    return right - left


def wrap(d, s, f, max_w):
    lines, cur = [], ""
    for word in s.split():
        trial = (cur + " " + word).strip()
        if text_w(d, trial, f) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def prep(role, s):
    """Apply the type role's casing (headlines are upper case)."""
    return s.upper() if TYPE[role]["upper"] else s


def key_word(text):
    """The word to colour in a headline: the longest one (the last if tied), lower-cased."""
    words = [w.strip(".,!?:;\"'()") for w in text.split()]
    cand = [w for w in words if len(w) >= 4]
    return max(reversed(cand), key=len).lower() if cand else ""


def layout(d, s, max_w, size, max_lines, bold=True, min_size=28, face=None):
    """Shrink the font until the text fits in max_lines lines inside max_w."""
    while True:
        f = font(size, bold, face)
        lines = wrap(d, s, f, max_w)
        fits = len(lines) <= max_lines and all(text_w(d, ln, f) <= max_w for ln in lines)
        if fits or size <= min_size:
            return f, lines, size
        size -= 6


def centered(d, cx, y, s, f, fill):
    d.text((cx - text_w(d, s, f) / 2, y), s, font=f, fill=fill)


def gradient(size, top, bottom):
    w, h = size
    ramp = np.linspace(0, 1, h)[:, None, None]
    arr = np.array(top)[None, None, :] + (np.array(bottom) - np.array(top))[None, None, :] * ramp
    return Image.fromarray(np.repeat(arr, w, axis=1).astype(np.uint8))


def make_glow(radius, color):
    d = radius * 2
    y, x = np.ogrid[:d, :d]
    dist = np.sqrt((x - radius) ** 2 + (y - radius) ** 2) / radius
    alpha = (np.clip(1 - dist, 0, 1) ** 2 * 110).astype(np.uint8)
    return Image.new("RGB", (d, d), color), Image.fromarray(alpha)


class Background:
    """Gradient plus soft glows that drift, and one quiet motif per story part (variant 0 to 3), so the plain
    background changes from part to part instead of looking the same for the whole video."""

    def __init__(self, size, theme, variant=0):
        self.size = size
        self.variant = int(variant) % 4
        top, bottom = theme["bg_top"], theme["bg_bottom"]
        a1, a2 = theme["accent"], theme["accent2"]
        pairs = [(a1, a2), (a2, a1), (a2, a2), (a1, a1)]          # which accent glows where, per part
        c1, c2 = pairs[self.variant]
        self.base = gradient(size, top, bottom)
        r = int(min(size) * (0.7 if self.variant != 2 else 0.85))
        self.r = r
        self.g1 = make_glow(r, c1)
        self.g2 = make_glow(r, c2)
        self.ink = a2 if self.variant in (1, 3) else a1
        w, h = size
        self.sp = max(40, int(min(size) * 0.085))
        self.layer = None
        if self.variant == 1:      # a drifting dot grid
            self.layer = Image.new("RGBA", (w + 2 * self.sp, h + 2 * self.sp), (0, 0, 0, 0))
            ld = ImageDraw.Draw(self.layer)
            rad = max(2, self.sp // 14)
            for yy in range(0, h + 2 * self.sp, self.sp):
                for xx in range(0, w + 2 * self.sp, self.sp):
                    ld.ellipse([xx - rad, yy - rad, xx + rad, yy + rad], fill=(*self.ink, 70))
        elif self.variant == 3:    # slow diagonal light bars
            self.layer = Image.new("RGBA", (w + h, h), (0, 0, 0, 0))
            ld = ImageDraw.Draw(self.layer)
            gap = max(90, int(min(size) * 0.22))
            for xx in range(-h, w + h, gap):
                ld.polygon([(xx, h), (xx + gap * 0.28, h), (xx + gap * 0.28 + h * 0.6, 0), (xx + h * 0.6, 0)],
                           fill=(*self.ink, 26))

    def frame(self, t):
        w, h = self.size
        img = self.base.copy()
        x1 = int(w * 0.2 + math.sin(t * 0.6) * w * 0.08) - self.r
        y1 = int(h * 0.22 + math.cos(t * 0.5) * h * 0.04) - self.r
        x2 = int(w * 0.85 + math.cos(t * 0.45) * w * 0.08) - self.r
        y2 = int(h * 0.8 + math.sin(t * 0.55) * h * 0.04) - self.r
        img.paste(self.g1[0], (x1, y1), self.g1[1])
        img.paste(self.g2[0], (x2, y2), self.g2[1])
        if self.variant == 1 and self.layer is not None:
            off = (t * self.sp * 0.35) % self.sp
            img.paste(self.layer, (int(-self.sp - off), int(-self.sp - off)), self.layer)
        elif self.variant == 3 and self.layer is not None:
            off = int((t * 0.04 * w) % (w * 0.22))
            img.paste(self.layer, (-h + off, 0), self.layer)
        elif self.variant == 2:    # rings that widen from low centre
            ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            for k in range(4):
                ph = (t * 0.18 + k / 4) % 1.0
                rad = int(ph * h * 0.75)
                od.ellipse([w // 2 - rad, int(h * 0.62) - rad, w // 2 + rad, int(h * 0.62) + rad],
                           outline=(*self.ink, int(60 * (1 - ph))), width=max(2, w // 200))
            img.paste(ov, (0, 0), ov)
        return img

class Backdrop:
    """Stock footage as the background of a graphic scene, graded to the video's colours.

    One ffmpeg process decodes the clip frame by frame. Every clip gets the same dimming, the same tint from the
    theme and the same vignette, so footage from different cameras looks like one video (one visual identity).
    If the clip ends early the last frame is held. close() must be called."""

    def __init__(self, size, theme, clip, start=0.0, dim=0.5, fps=30):
        import subprocess

        import imageio_ffmpeg
        self.size, self.last, self.fps = size, None, fps
        W, H = size
        self.dim = dim
        self.tint = np.array(theme["bg_top"], dtype=np.float32)[None, None, :]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 1.41
        low = np.clip((yy / H - 0.62) / 0.38, 0, 1)   # darker low down, where the captions sit
        self.mask = (1.0 - 0.45 * r ** 2 - 0.30 * low)[:, :, None].astype(np.float32)
        cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-stream_loop", "-1", "-ss", f"{max(start, 0):.2f}",
               "-i", str(clip), "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps}",
               "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        first = self._read()
        if first is None:
            self.close()
            raise RuntimeError("could not decode the backdrop clip")
        self.last = first

    def _read(self):
        n = self.size[0] * self.size[1] * 3
        buf = self.proc.stdout.read(n)
        if len(buf) < n:
            return None
        return np.frombuffer(buf, dtype=np.uint8).reshape(self.size[1], self.size[0], 3)

    def frame(self, t):
        arr = self._read()
        if arr is None:
            arr = self.last
        self.last = arr
        out = arr.astype(np.float32) * self.dim + self.tint * 0.3
        out = np.clip(out * self.mask, 0, 255).astype(np.uint8)
        return Image.fromarray(out)

    def close(self):
        try:
            self.proc.kill()
            self.proc.stdout.close()
        except Exception:
            pass