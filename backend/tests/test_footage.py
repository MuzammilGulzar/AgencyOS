import json
from pathlib import Path

from app.agents.footage import fetch_footage
from app.agents.scout import plan_footage

data = json.loads(Path("production/short.json").read_text(encoding="utf-8"))
plan = plan_footage(data)
data = fetch_footage(data, plan, Path("production/clips/short"))

Path("production/short_footage.json").write_text(
    json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
)
for s in data["scenes"]:
    c = s["clip"]
    found = f"{c['query']!r} ({c['duration']}s clip)" if c else "NO CLIP (abstract or none found)"
    print(s["number"], f"needs {s['duration_sec']}s ->", found)