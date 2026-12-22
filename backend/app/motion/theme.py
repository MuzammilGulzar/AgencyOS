from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

# Fonts. Put open-licensed files in backend/assets/fonts/ (see TYPE below for which role uses which):
#   display.ttf    heavy headline face, e.g. Montserrat ExtraBold or Oswald Bold  (SIL OFL)
#   body_bold.ttf  bold text face, e.g. Inter Bold or Montserrat SemiBold         (SIL OFL)
#   body.ttf       regular text face, e.g. Inter Regular or Montserrat Medium     (SIL OFL)
# Older names still work: head.ttf / bold.ttf (display and bold), regular.ttf (body).
ASSETS = Path(__file__).resolve().parents[2] / "assets" / "fonts"

SYSTEM_BOLD = [
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
SYSTEM_REGULAR = [
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
FACES = {
    "display": [ASSETS / "display.ttf", ASSETS / "head.ttf", ASSETS / "bold.ttf", *SYSTEM_BOLD],
    "body_bold": [ASSETS / "body_bold.ttf", ASSETS / "bold.ttf", *SYSTEM_BOLD],
    "body": [ASSETS / "body.ttf", ASSETS / "regular.ttf", *SYSTEM_REGULAR],
}


@lru_cache(maxsize=256)
def font(size: int, bold: bool = True, face: str | None = None):
    """face: 'display' | 'body_bold' | 'body'. Without it, bold means display and not bold means body."""
    face = face or ("display" if bold else "body")
    for p in FACES[face]:
        if Path(p).exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default(size)


# Type scale for phone screens, in pixels at a 1080-wide frame (templates multiply by Ctx.u).
# Rule of thumb for Reels/Shorts: nothing a viewer must read is smaller than 40 px at 1080 wide.
TYPE = {
    "headline": dict(face="display", size=124, lines=3, upper=True),     # the one big statement
    "title": dict(face="display", size=88, lines=2, upper=True),         # section / list heading
    "stat": dict(face="display", size=260, lines=1, upper=False),        # a number or a year
    "bullet": dict(face="body_bold", size=58, lines=2, upper=False),     # list item
    "label": dict(face="body_bold", size=54, lines=2, upper=False),      # text under a number, chart label
    "subtitle": dict(face="body", size=46, lines=3, upper=False),        # supporting line
    "chart": dict(face="body_bold", size=42, lines=1, upper=False),      # chart values and axis text
}

THEMES = {
    "neon": {
        "bg_top": (8, 10, 28), "bg_bottom": (28, 10, 52),
        "accent": (0, 200, 255), "accent2": (170, 90, 255),
        "text": (245, 247, 255), "muted": (150, 160, 190), "panel": (30, 28, 70),
    },
    "doc": {
        "bg_top": (18, 18, 20), "bg_bottom": (34, 30, 26),
        "accent": (232, 170, 60), "accent2": (200, 90, 60),
        "text": (242, 238, 230), "muted": (160, 152, 140), "panel": (46, 42, 38),
    },
    # "ref" is the look in use today: deep navy, one warm yellow accent, white text.
    # Contrast is raised so text stays readable on a phone in daylight.
    "ref": {
        "bg_top": (8, 28, 52), "bg_bottom": (10, 14, 24),
        "accent": (255, 204, 0), "accent2": (64, 220, 255),
        "text": (255, 255, 255), "muted": (176, 188, 200), "panel": (22, 48, 82),
    },
}