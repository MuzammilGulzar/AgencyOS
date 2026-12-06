import json
import sys
import time
from pathlib import Path

from app.agents.assembler import assemble, credits
from app.agents.motion_designer import design_graphics
from app.services.align import caption_words
from app.services.captions import build_ass

preview = "full" not in sys.argv  # `python -m tests.test_assemble full` for the real thing
timed = Path("production/short_timed.json")
words_file = Path("production/audio/short/words.json")
if not (timed.exists() and words_file.exists()):
    raise SystemExit("Run `python -m tests.test_voiceover` first.")

data = json.loads(timed.read_text(encoding="utf-8"))
words = json.loads(words_file.read_text(encoding="utf-8"))

# Scenes with no stock clip need a graphic. Design them now, using the real durations.
needs = [s for s in data["scenes"]
         if not (s.get("clip") and Path(s["clip"]["file"]).exists())
         and not (s.get("graphic") or {}).get("spec")]
if needs:
    print(f"Designing graphics for {len(needs)} scenes (one model call)...")
    specs = {m.scene_number: m.model_dump() for m in design_graphics(needs).scenes}
    for s in needs:
        if s["number"] in specs:
            s["graphic"] = {"spec": specs[s["number"]]}
    timed.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

caps = caption_words(data["scenes"], words, data["narration_sec"])
ass = Path("production/captions/short.ass")
ass.parent.mkdir(parents=True, exist_ok=True)
ass.write_text(build_ass(caps, data["aspect_ratio"], "shorts"), encoding="utf-8")

plain = "plain" in sys.argv  # `plain` = no crossfades, music or SFX, to compare
name = ("short_preview" if preview else "short_final") + ("_plain" if plain else "") + ".mp4"

start = time.time()
print("Rendering", "PREVIEW (half size)" if preview else "FULL size", "...")
out = assemble(data, Path("production/videos") / name, ass, "shorts", preview, polish=not plain)
print(f"Done in {time.time() - start:.0f}s -> {out}")

lines = credits(data)
Path("production/short_credits.txt").write_text("\n".join(lines), encoding="utf-8")
print("Credits for the description:", lines or "none (no stock clips used)")