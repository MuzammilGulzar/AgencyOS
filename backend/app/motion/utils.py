import math
from dataclasses import dataclass

import numpy as np
from PIL import Image

from .theme import font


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
    def col(self):  # width of the text column
        return int(min(self.W * 0.84, 1500 * self.u))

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


def layout(d, s, max_w, size, max_lines, bold=True, min_size=28):
    """Shrink the font until the text fits in max_lines lines inside max_w."""
    while True:
        f = font(size, bold)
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
    """Gradient plus two soft glows that drift slowly, so even static scenes feel alive."""

    def __init__(self, size, theme):
        self.size = size
        self.base = gradient(size, theme["bg_top"], theme["bg_bottom"])
        r = int(min(size) * 0.7)
        self.r = r
        self.g1 = make_glow(r, theme["accent"])
        self.g2 = make_glow(r, theme["accent2"])

    def frame(self, t):
        w, h = self.size
        img = self.base.copy()
        x1 = int(w * 0.2 + math.sin(t * 0.6) * w * 0.08) - self.r
        y1 = int(h * 0.22 + math.cos(t * 0.5) * h * 0.04) - self.r
        x2 = int(w * 0.85 + math.cos(t * 0.45) * w * 0.08) - self.r
        y2 = int(h * 0.8 + math.sin(t * 0.55) * h * 0.04) - self.r
        img.paste(self.g1[0], (x1, y1), self.g1[1])
        img.paste(self.g2[0], (x2, y2), self.g2[1])
        return img