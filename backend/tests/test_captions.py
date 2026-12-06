import json
import subprocess
from pathlib import Path

import imageio_ffmpeg

from app.services.align import caption_words
from app.services.captions import build_ass

timed = Path("production/short_timed.json")
words_file = Path("production/audio/short/words.json")
if not (timed.exists() and words_file.exists()):
    raise SystemExit("Run `python -m tests.test_voiceover` successfully first.")

data = json.loads(timed.read_text(encoding="utf-8"))
words = json.loads(words_file.read_text(encoding="utf-8"))

caps = caption_words(data["scenes"], words, data["narration_sec"])
ass = build_ass(caps, data["aspect_ratio"], style="shorts")

Path("production/captions").mkdir(parents=True, exist_ok=True)
ass_path = Path("production/captions/short.ass")
ass_path.write_text(ass, encoding="utf-8")
print("caption words:", len(caps), "| subtitle events:", ass.count("Dialogue:"))
for c in caps[:8]:
    print(f"  {c['start']:.2f}-{c['end']:.2f}  {c['text']}")

ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
filters = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
print("ffmpeg has 'ass' filter:", " ass " in filters, "| 'subtitles' filter:", " subtitles " in filters)

# Preview: captions over a plain dark background, with the voiceover.
W, H = (1080, 1920) if data["aspect_ratio"] == "9:16" else (1920, 1080)
cmd = [
    ffmpeg, "-y", "-loglevel", "error",
    "-f", "lavfi", "-i", f"color=c=0x14142a:s={W}x{H}:r=30:d={data['total_sec']}",
    "-i", data["audio_file"],
    "-vf", f"ass={ass_path.as_posix()}",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
    "production/captions/preview.mp4",
]
r = subprocess.run(cmd, capture_output=True, text=True)
print("preview:", "production/captions/preview.mp4" if r.returncode == 0 else "FAILED\n" + r.stderr[-500:])