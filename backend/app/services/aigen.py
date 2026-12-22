"""Optional: make a short clip with Google's video model when stock footage has nothing that fits.

OFF by default. Turn it on in ref_style.json:  "generate": {"enabled": true, "max_clips": 2}
Rules that protect your money and your quota:
  - only a scene that NEEDS footage (footage_need >= min_need) and found no stock clip is ever generated;
  - at most max_clips per video, one attempt per scene, never retried by itself;
  - a finished clip is saved in the run folder and reused; a failure is written to gen.json and not repeated
    (delete gen.json to try again);
  - any error is printed and the video simply goes on with a graphic: this step can never stop a run.
This needs billing on the Google account (video generation is a paid-tier feature) and a recent google-genai package
(pip install -U google-genai). Output carries Google's invisible SynthID watermark; tell YouTube the video contains
realistic AI-generated footage (Upload > Altered content).
"""
import base64
import json
import os
import time
from pathlib import Path

CREDIT = "AI-generated video (Google Gemini Omni)"
STOP_WORDS = ("quota", "billing", "permission", "api key", "api_key", "unauthor", "exhausted", "429", "403", "401")


def _client():
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except Exception:
        pass
    from google import genai
    key = os.getenv("GOOGLE_API_KEY")
    if not key:
        raise RuntimeError("GOOGLE_API_KEY is not set in .env")
    client = genai.Client(api_key=key)
    if not hasattr(client, "interactions"):
        raise RuntimeError("this google-genai version cannot make video: run  pip install -U google-genai")
    return client


def make_clip(prompt: str, path: Path, portrait: bool, model: str, resolution: str) -> None:
    """One request to the video model; saves an mp4 at `path`. Raises on any problem."""
    client = _client()
    fmt = {"type": "video", "aspect_ratio": "9:16" if portrait else "16:9", "resolution": resolution, "delivery": "uri"}
    interaction = client.interactions.create(model=model, input=prompt, response_format=fmt)
    video = interaction.output_video
    path.parent.mkdir(parents=True, exist_ok=True)
    uri = getattr(video, "uri", None)
    if uri:
        name = uri.rstrip("/").split("/")[-1]
        for _ in range(72):   # up to 6 minutes
            info = client.files.get(name=f"files/{name}")
            state = info.state.name
            if state == "ACTIVE":
                break
            if state == "FAILED":
                raise RuntimeError("the video model reported FAILED")
            time.sleep(5)
        else:
            raise RuntimeError("timed out waiting for the generated video")
        client.files.download(file=uri, destination=str(path))
    else:
        path.write_bytes(base64.b64decode(video.data))
    if not path.exists() or path.stat().st_size < 30_000:
        raise RuntimeError("the generated file is empty")


def build_prompt(beat) -> str:
    base = (getattr(beat, "video_prompt", "") or getattr(beat, "image_prompt", "") or "").strip()
    cam = (getattr(beat, "camera_movement", "") or "").strip()
    return (f"{base} {('Camera: ' + cam + '.') if cam else ''} Photorealistic documentary footage, natural light, "
            "calm, steady shot, suitable as a background for text. No text, no captions, no logos, no recognisable "
            "real people, no music.").strip()


def generate_missing(data: dict, by_beat: dict, cfg: dict, out_dir: Path, log_file: Path, want: set | None = None) -> dict:
    """Fill the scenes that need footage but have none. Returns data (scenes get scene['bg'] set).
    want: when the video plan is in use, the piece numbers the plan asked footage for (only those are candidates)."""
    if not cfg.get("enabled"):
        return data
    from .flow import footage_need
    portrait = data["aspect_ratio"] == "9:16"
    max_clips = int(cfg.get("max_clips", 2))
    min_need = int(cfg.get("min_need", 3))
    model = cfg.get("model", "gemini-omni-1.1-flash")
    resolution = cfg.get("resolution", "720p")
    log = json.loads(log_file.read_text(encoding="utf-8")) if log_file.exists() else {}

    cands = []
    for s in data["scenes"]:
        b = by_beat.get(s["number"])
        if s.get("clip") or s.get("bg") or b is None or not b.concrete:
            continue
        if want is not None and s["number"] not in want:
            continue
        need = 3 if want is not None else footage_need(b)
        if need >= min_need and (b.video_prompt or b.image_prompt):
            cands.append((need, s, b))
    cands.sort(key=lambda x: (-x[0], x[1]["number"]))
    made = 0
    for need, s, b in cands:
        key = str(s["number"])
        path = out_dir / f"gen_{s['number']}.mp4"
        if made >= max_clips:
            break
        if path.exists() and path.stat().st_size > 30_000:
            ok = True
        elif log.get("_stopped"):
            print(f"          generation is paused ({log['_stopped'][:60]}); delete gen.json to try again", flush=True)
            break
        elif key in log and log[key].get("error"):
            print(f"          scene {s['number']}: generation failed before ({log[key]['error'][:60]}); not repeating", flush=True)
            continue
        else:
            prompt = build_prompt(b)
            print(f"          scene {s['number']}: generating a clip ({model}, {resolution}) ...", flush=True)
            try:
                make_clip(prompt, path, portrait, model, resolution)
                log[key] = {"prompt": prompt, "file": str(path), "model": model}
                ok = True
            except Exception as e:
                msg = f"{type(e).__name__}: {e}"
                print(f"          scene {s['number']}: generation failed: {msg[:200]}", flush=True)
                log[key] = {"prompt": prompt, "error": msg[:300]}
                path.unlink(missing_ok=True)
                ok = False
                if any(w in msg.lower() for w in STOP_WORDS):
                    print("          generation stopped (account, quota or billing)", flush=True)
                    log["_stopped"] = msg[:200]
                    log_file.write_text(json.dumps(log, indent=2), encoding="utf-8")
                    break
            log_file.write_text(json.dumps(log, indent=2), encoding="utf-8")
        if ok:
            made += 1
            s["bg"] = {"file": str(path), "start": 0.0, "dim": 0.9, "id": f"gen{s['number']}", "credit": CREDIT,
                       "query": (log.get(key) or {}).get("prompt", "")[:80], "generated": True}
    if made:
        print(f"          {made} AI-generated clip(s) used: tell YouTube the video contains altered or synthetic content", flush=True)
    return data