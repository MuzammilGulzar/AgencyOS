"""Render still frames of every template, portrait (9:16) and landscape (16:9), no ffmpeg or models.
Run from backend/:  python -m tests.test_typography
Writes production/type_test/typography_sheet.png. Dashed lines show the graphics zone.
"""
from pathlib import Path

from PIL import Image, ImageDraw

from app.motion.templates import TEMPLATES
from app.motion.theme import THEMES
from app.motion.utils import Background, Ctx

BLANK = dict(headline="", subline="", number_start=0.0, number_end=0.0, prefix="", suffix="",
             bullets=[], labels=[], values=[], layout="none", items=[], items2=[], icon="none")
SAMPLES = [
    ("title_card", dict(headline="Stronger predictions", subline="Combining many decision trees beats one")),
    ("bullet_reveal", dict(headline="Why trees overfit", bullets=[
        "Single trees memorize noise", "Small data changes alter them", "Forests average that away"])),
    ("big_number", dict(headline="Random Forests trademarked", number_start=0, number_end=2006)),
    ("big_number", dict(headline="of trees must agree", number_start=0, number_end=63.2, suffix="%")),
    ("bar_chart", dict(headline="Accuracy by model", labels=["One tree", "Forest"], values=[81, 94], suffix="%")),
    ("diagram", dict(layout="fan_in", icon="tree", headline="", items=["Tree", "Tree", "Tree", "Tree"], items2=["Majority vote"])),
    ("diagram", dict(layout="flow", icon="gear", headline="How it trains", items=["Sample data", "Grow trees", "Combine votes"])),
    ("diagram", dict(layout="compare", headline="", items=["One tree", "Overfits easily", "Unstable"], items2=["Forest", "Averages out noise", "More stable"])),
    ("diagram", dict(layout="fan_out", icon="data", headline="", items=["Sample", "Sample", "Sample", "Sample"], items2=["Original data"])),
    ("diagram", dict(layout="pick", icon="none", headline="Random features", items=["Age", "Income", "Height", "Region", "Tenure", "Plan"], items2=["Income", "Region"])),
    ("timeline", dict(headline="Key moments", labels=["Artificial neuron", "Perceptron", "Backpropagation", "Deep learning boom"], values=[1943, 1958, 1986, 2012])),
    ("donut", dict(headline="Where the votes go", labels=["Class A", "Class B", "Class C"], values=[62, 25, 8], suffix="%")),
    ("line_chart", dict(headline="Error falls with more trees", labels=["10", "50", "100", "200"], values=[18, 11, 8.5, 8], suffix="%")),
    ("cta_card", dict(headline="Many weak trees make one strong forest", subline="Follow for more")),
]


def frame(name, spec, size, theme):
    p = {**BLANK, **spec}
    img = Background(size, THEMES[theme]).frame(4.0)
    d = ImageDraw.Draw(img)
    c = Ctx(size[0], size[1], THEMES[theme])
    TEMPLATES[name](img, d, 4.0, 5.0, p, c)
    for y in (c.zone_top, c.zone_bottom):  # the zone the graphics must stay inside
        for x in range(0, size[0], 40):
            d.line([(x, y), (x + 20, y)], fill=(255, 0, 90), width=2)
    return img


def sheet(size, theme, out, tile_w):
    tiles = [frame(n, s, size, theme).resize((tile_w, int(tile_w * size[1] / size[0]))) for n, s in SAMPLES]
    cols, pad = 3, 10
    w, h = tiles[0].size
    rows = -(-len(tiles) // cols)
    img = Image.new("RGB", (cols * (w + pad) + pad, rows * (h + pad) + pad), (30, 30, 30))
    for i, t in enumerate(tiles):
        img.paste(t, (pad + (i % cols) * (w + pad), pad + (i // cols) * (h + pad)))
    img.save(out)


if __name__ == "__main__":
    out = Path("production/type_test")
    out.mkdir(parents=True, exist_ok=True)
    sheet((1080, 1920), "ref", out / "typography_portrait.png", 360)
    sheet((1920, 1080), "ref", out / "typography_landscape.png", 620)
    print("written to", out)