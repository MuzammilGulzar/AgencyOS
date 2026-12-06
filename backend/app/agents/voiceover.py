# import json
# from pathlib import Path

# from ..services.align import scene_bounds, transcribe_words
# from ..services.tts import synthesize

# TAIL = 0.6  # seconds of silence after the last word


# def narrate(data: dict, out_dir: Path) -> dict:
#     out_dir.mkdir(parents=True, exist_ok=True)
#     wav = out_dir / "voice.wav"

#     text = " ".join(s["narration"] for s in data["scenes"])
#     seconds = synthesize(text, wav)
#     words = transcribe_words(wav)
#     bounds = scene_bounds(data["scenes"], words, seconds, TAIL)

#     for scene, start, end in zip(data["scenes"], bounds, bounds[1:]):
#         scene.setdefault("estimated_sec", scene["duration_sec"])
#         scene["start_sec"] = round(start, 2)
#         scene["end_sec"] = round(end, 2)
#         scene["duration_sec"] = round(end - start, 2)

#     data["audio_file"] = str(wav)
#     data["narration_sec"] = round(seconds, 2)
#     data["total_sec"] = round(bounds[-1], 2)
#     (out_dir / "words.json").write_text(json.dumps(words, indent=2), encoding="utf-8")
#     return data

import json
from pathlib import Path

from ..services.align import scene_bounds, transcribe_words
from ..services.tts import synthesize

TAIL = 0.6  # seconds of silence after the last word


def narrate(data: dict, out_dir: Path, gap: float = 0.0) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    wav = out_dir / "voice.wav"

    text = " ".join(s["narration"] for s in data["scenes"])
    seconds = synthesize(text, wav, gap)
    words = transcribe_words(wav)
    bounds = scene_bounds(data["scenes"], words, seconds, TAIL)

    for scene, start, end in zip(data["scenes"], bounds, bounds[1:]):
        scene.setdefault("estimated_sec", scene["duration_sec"])
        scene["start_sec"] = round(start, 2)
        scene["end_sec"] = round(end, 2)
        scene["duration_sec"] = round(end - start, 2)

    data["audio_file"] = str(wav)
    data["narration_sec"] = round(seconds, 2)
    data["total_sec"] = round(bounds[-1], 2)
    (out_dir / "words.json").write_text(json.dumps(words, indent=2), encoding="utf-8")
    return data