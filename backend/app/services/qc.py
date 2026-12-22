"""The render gate and the quality check of the finished file (the owner's profile asks for both).

verify_coverage   BEFORE rendering: every moment of the timeline has a picture, no gap longer than 1 s, no zero-length
                  scene, no unknown picture type. Missing clip files are repaired (the scene falls back to the designed
                  background, never to nothing). The report carries a hash of the timeline and the assets, so a report
                  for an older timeline is never accepted. If a gap cannot be repaired the render is blocked and the
                  scene numbers and timestamps are listed.
post_render_qc    AFTER rendering: opens the real file with FFmpeg: duration, size, frame rate, codecs, black frames,
                  frozen frames, long silence, audio clipping. Writes qc.json with timestamps.
Plain code, no model request."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()
MAX_GAP = 1.0


def _known_templates() -> set[str]:
    from ..motion.templates import TEMPLATES
    return set(TEMPLATES)


def timeline_hash(data: dict) -> str:
    h = hashlib.sha256()
    for s in data["scenes"]:
        spec = (s.get("graphic") or {}).get("spec") or {}
        bg = s.get("bg") or {}
        f = Path(bg["file"]) if bg.get("file") else None
        size = f.stat().st_size if f and f.exists() else -1
        clip = s.get("clip") or {}
        h.update(json.dumps([s["number"], round(s.get("start_sec", 0), 2), round(s.get("end_sec", 0), 2),
                             spec.get("template"), spec.get("items"), spec.get("icons"), spec.get("carry"),
                             bg.get("file"), size, clip.get("file"), s.get("look"), s.get("cam")], default=str).encode())
    h.update(str(data.get("total_sec")).encode())
    return h.hexdigest()[:16]


def verify_coverage(data: dict, out_file: Path | None = None) -> dict:
    """Check (and repair what is repairable in) the timeline. Raises SystemExit when a gap cannot be repaired."""
    known = _known_templates()
    scenes = data["scenes"]
    issues, repaired, hard = [], [], []
    prev_end = 0.0
    for s in scenes:
        n, a, b = s["number"], float(s.get("start_sec", 0)), float(s.get("end_sec", 0))
        if b - a <= 0.05:
            hard.append(f"scene {n}: zero length at {a:.2f}s")
        if a - prev_end > MAX_GAP:
            hard.append(f"gap of {a - prev_end:.1f}s before scene {n} ({prev_end:.2f}s to {a:.2f}s)")
        elif a - prev_end > 0.05:
            issues.append(f"small gap of {a - prev_end:.2f}s before scene {n}")
        prev_end = max(prev_end, b)
        bg = s.get("bg")
        if bg and not (bg.get("file") and Path(bg["file"]).exists() and Path(bg["file"]).stat().st_size > 1000):
            s["bg"] = None
            if s.get("look") in ("broll", "overlay"):
                s["look"] = "graphic"
            repaired.append(f"scene {n}: clip file missing, now the designed animated background ({a:.1f}s)")
        clip = s.get("clip")
        spec = (s.get("graphic") or {}).get("spec")
        clip_ok = bool(clip and clip.get("file") and Path(clip["file"]).exists())
        if clip and not clip_ok and not spec:
            hard.append(f"scene {n}: its footage file is missing and it has no graphic ({a:.1f}s to {b:.1f}s)")
        if not clip_ok and not spec:
            hard.append(f"scene {n}: nothing to show ({a:.1f}s to {b:.1f}s)")
        elif spec and spec.get("template") not in known:
            hard.append(f"scene {n}: unknown picture type '{spec.get('template')}'")
    total = float(data.get("total_sec") or prev_end)
    if scenes and total - prev_end > MAX_GAP:
        hard.append(f"the last scene ends at {prev_end:.1f}s but the video runs to {total:.1f}s")
    report = {"ok": not hard, "hash": timeline_hash(data), "scenes": len(scenes), "total_sec": round(total, 2),
              "issues": issues, "repaired": repaired, "blocking": hard}
    if out_file:
        Path(out_file).write_text(json.dumps(report, indent=2), encoding="utf-8")
    if hard:
        raise SystemExit("Render blocked: the timeline has visual gaps that could not be repaired:\n  - "
                         + "\n  - ".join(hard) + "\nSee coverage.json in the run folder.")
    return report


def coverage_is_current(report_file: Path, data: dict) -> bool:
    try:
        r = json.loads(Path(report_file).read_text(encoding="utf-8"))
        return bool(r.get("ok")) and r.get("hash") == timeline_hash(data)
    except Exception:
        return False


def _run(args: list[str]) -> str:
    return subprocess.run([FF, "-hide_banner", *args], capture_output=True, text=True).stderr


def post_render_qc(video: Path, expected_sec: float, aspect: str = "9:16", preview: bool = True,
                   out_file: Path | None = None) -> dict:
    """Inspect the finished file. Returns {passed, issues, ...} and writes qc.json."""
    video = Path(video)
    issues, info = [], {}
    if not video.exists() or video.stat().st_size < 10_000:
        rep = {"passed": False, "issues": ["the video file is missing or empty"], "info": {}}
        if out_file:
            Path(out_file).write_text(json.dumps(rep, indent=2), encoding="utf-8")
        return rep
    head = _run(["-i", str(video)])
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", head)
    dur = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0
    v = re.search(r"Video: (\w+).*?, (\d+)x(\d+).*?, ([\d.]+) fps", head, re.S)
    a = re.search(r"Audio: (\w+).*?, (\d+) Hz", head)
    info = {"duration": round(dur, 2), "video_codec": v[1] if v else None, "size": f"{v[2]}x{v[3]}" if v else None,
            "fps": float(v[4]) if v else None, "audio_codec": a[1] if a else None, "audio_hz": int(a[2]) if a else None}
    if abs(dur - expected_sec) > 1.0:
        issues.append(f"duration {dur:.1f}s differs from the timeline {expected_sec:.1f}s")
    if not v:
        issues.append("no video stream")
    else:
        w, h = int(v[2]), int(v[3])
        want = (1080, 1920) if aspect == "9:16" else (1920, 1080)
        if (w, h) != want and (w * 2, h * 2) != want:
            issues.append(f"frame size {w}x{h} is not {want[0]}x{want[1]} (or its half-size preview)")
        if float(v[4]) < 24:
            issues.append(f"frame rate {v[4]} fps is low")
    if not a:
        issues.append("no audio stream")

    log = _run(["-i", str(video), "-vf", "blackdetect=d=0.4:pix_th=0.10,freezedetect=n=-60dB:d=2.5",
                "-af", "silencedetect=n=-45dB:d=2.0,volumedetect", "-f", "null", "-"])
    for st, en in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log):
        st, en = float(st), float(en)
        if en <= 0.5 or st >= dur - 0.8:     # a fade in or out at the very ends is intended
            continue
        issues.append(f"black frames from {st:.1f}s to {en:.1f}s")
    for st in re.findall(r"freeze_start: ([\d.]+)", log):
        issues.append(f"frozen picture from {float(st):.1f}s")
    for st in re.findall(r"silence_start: ([\d.]+)", log):
        if float(st) < dur - 2.5:
            issues.append(f"silence of 2s or more at {float(st):.1f}s")
    mx = re.search(r"max_volume: (-?[\d.]+) dB", log)
    if mx:
        info["max_volume_db"] = float(mx[1])
        if float(mx[1]) >= -0.1:
            issues.append(f"audio peaks at {mx[1]} dB (clipping)")
    rep = {"passed": not issues, "issues": issues, "info": info}
    if out_file:
        Path(out_file).write_text(json.dumps(rep, indent=2), encoding="utf-8")
    return rep