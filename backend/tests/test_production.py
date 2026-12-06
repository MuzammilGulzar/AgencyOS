import json
from pathlib import Path

from app.graph.builder import production_graph

state = {"topic": "Convolutional neural networks"}  # change to match your script's topic
for kind in ("short",):  # add "long" once short works
    p = Path(f"{kind}_script.md")
    if p.exists():
        state[f"{kind}_script"] = p.read_text(encoding="utf-8")

out = production_graph.invoke(state)

Path("production").mkdir(exist_ok=True)
for kind, prod in out["productions"].items():
    d = prod["data"]
    Path(f"production/{kind}.json").write_text(
        json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    Path(f"production/{kind}.md").write_text(prod["markdown"], encoding="utf-8")
    Path(f"production/{kind}.srt").write_text(prod["srt"], encoding="utf-8")
    print(kind, "| scenes:", len(d["scenes"]), "| total seconds:", d["total_sec"])