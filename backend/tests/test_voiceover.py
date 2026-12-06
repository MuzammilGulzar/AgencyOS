import json
from pathlib import Path

from app.agents.producer import render_srt
from app.agents.voiceover import narrate

src = Path("production/short_graphics.json")
if not src.exists():
    src = Path("production/short.json")

data = json.loads(src.read_text(encoding="utf-8"))
data = narrate(data, Path("production/audio/short"))

Path("production/short_timed.json").write_text(
    json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
Path("production/short_timed.srt").write_text(render_srt(data), encoding="utf-8")

words = json.loads(Path("production/audio/short/words.json").read_text(encoding="utf-8"))
print("HEARD:", " ".join(w["word"] for w in words), "\n")
for s in data["scenes"]:
    print(f"Scene {s['number']:>2}: {s['start_sec']:>5}s -> {s['end_sec']:>5}s "
          f"(estimated {s['estimated_sec']}s, real {s['duration_sec']}s)")
print("\nAudio:", data["narration_sec"], "s | Total with tail:", data["total_sec"], "s")