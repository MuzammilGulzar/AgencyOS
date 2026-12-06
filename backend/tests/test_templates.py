import time
from pathlib import Path

from app.motion.render import render_scene

BASE = {"headline": "", "subline": "", "number_start": 0, "number_end": 0,
        "prefix": "", "suffix": "", "bullets": [], "labels": [], "values": []}

SAMPLES = {
    "title_card": {"headline": "How AI Sees Images", "subline": "A 30 second explainer"},
    "big_number": {"headline": "parameters in one layer", "number_start": 19000000, "number_end": 27},
    "bullet_reveal": {"headline": "What a CNN learns", "bullets": [
        "Edges in early layers", "Shapes in the middle", "Whole objects at the end"]},
    "bar_chart": {"headline": "Adoption over time", "labels": ["2019", "2020", "2021"],
                  "values": [12, 28, 45], "suffix": "%"},
    "cta_card": {"headline": "Want more quick breakdowns?", "subline": "Subscribe"},
}

for name, extra in SAMPLES.items():
    start = time.time()
    out = Path(f"production/graphics/test/{name}.mp4")
    render_scene(name, {**BASE, **extra}, 4, "9:16", out, theme="neon", preview=True)
    print(f"{name}: {time.time() - start:.1f}s -> {out}")

render_scene("title_card", {**BASE, **SAMPLES["title_card"]}, 4, "16:9",
             Path("production/graphics/test/doc_title.mp4"), theme="doc", preview=True)
print("doc theme (16:9) done")