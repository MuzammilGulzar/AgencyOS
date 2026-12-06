from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

# Drop bold.ttf / regular.ttf (any open-licensed font, e.g. Inter or Poppins) into
# backend/assets/fonts/ to override the defaults below.
ASSETS = Path(__file__).resolve().parents[2] / "assets" / "fonts"

BOLD = [
    ASSETS / "bold.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
REGULAR = [
    ASSETS / "regular.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


@lru_cache(maxsize=256)
def font(size: int, bold: bool = True):
    for p in BOLD if bold else REGULAR:
        if Path(p).exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default(size)


THEMES = {
    "neon": {
        "bg_top": (8, 10, 28), "bg_bottom": (28, 10, 52),
        "accent": (0, 200, 255), "accent2": (170, 90, 255),
        "text": (245, 247, 255), "muted": (150, 160, 190),
    },
    "doc": {
        "bg_top": (18, 18, 20), "bg_bottom": (34, 30, 26),
        "accent": (232, 170, 60), "accent2": (200, 90, 60),
        "text": (242, 238, 230), "muted": (160, 152, 140),
    },
        "ref": {
        "bg_top": (9, 31, 55), "bg_bottom": (31, 33, 35),
        "accent": (255, 200, 70), "accent2": (146, 159, 154),
        "text": (240, 243, 244), "muted": (146, 159, 154),
    },
}