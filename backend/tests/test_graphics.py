import json
from pathlib import Path

from app.agents.motion_designer import design_graphics
from app.motion.render import render_scene

data = json.loads(Path("production/short_footage.json").read_text(encoding="utf-8"))
missing = [s for s in data["scenes"] if not s.get("clip")]

plan = design_graphics(missing)
specs = {m.scene_number: m for m in plan.scenes}

for s in missing:
    spec = specs.get(s["number"])
    if not spec:
        continue
    out = Path(f"production/graphics/short/scene_{s['number']}.mp4")
    render_scene(spec.template, spec.model_dump(), s["duration_sec"], data["aspect_ratio"],
                 out, theme="neon", preview=True)
    s["graphic"] = {"template": spec.template, "file": str(out)}
    print(s["number"], spec.template, "|", spec.headline, "|", s["duration_sec"], "s")

Path("production/short_graphics.json").write_text(
    json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")