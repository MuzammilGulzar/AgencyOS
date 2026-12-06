# import subprocess
# from pathlib import Path

# import imageio_ffmpeg

# from ..motion.render import SIZES, render_scene
# from ..services.captions import STYLES

# FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
# FPS = 30

# BASE_PARAMS = {
#     "headline": "", "subline": "", "number_start": 0, "number_end": 0,
#     "prefix": "", "suffix": "", "bullets": [], "labels": [], "values": [],
# }


# def _run(cmd: list[str]) -> None:
#     r = subprocess.run(cmd, capture_output=True, text=True)
#     if r.returncode != 0:
#         raise RuntimeError(r.stderr[-800:])


# def has_filter(name: str) -> bool:
#     out = subprocess.run([FFMPEG, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
#     return f" {name} " in out


# def _filter_path(p) -> str:
#     """Make a path safe inside an FFmpeg filter string (Windows drive colons need escaping)."""
#     p = Path(p).resolve()
#     try:
#         return p.relative_to(Path.cwd().resolve()).as_posix()
#     except ValueError:
#         return p.as_posix().replace(":", "\\:")


# def _stock_segment(clip_file: str, duration: float, size: tuple, out: Path) -> None:
#     W, H = size
#     _run([
#         FFMPEG, "-y", "-loglevel", "error",
#         "-stream_loop", "-1", "-i", str(clip_file),  # loops the clip if it is too short
#         "-t", f"{duration:.2f}",
#         "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}",
#         "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out),
#     ])


# def _fallback_spec(scene: dict) -> dict:
#     return {"template": "title_card", "headline": scene.get("on_screen_text") or scene["title"], "subline": ""}


# def build_segments(data: dict, seg_dir: Path, theme: str, preview: bool) -> list[Path]:
#     aspect = data["aspect_ratio"]
#     W, H = SIZES[aspect]
#     if preview:
#         W, H = W // 2, H // 2
#     seg_dir.mkdir(parents=True, exist_ok=True)

#     paths = []
#     for s in data["scenes"]:
#         out = seg_dir / f"scene_{s['number']}.mp4"
#         clip = s.get("clip")
#         if clip and Path(clip["file"]).exists():
#             _stock_segment(clip["file"], s["duration_sec"], (W, H), out)
#             kind = "stock"
#         else:
#             spec = (s.get("graphic") or {}).get("spec") or _fallback_spec(s)
#             render_scene(spec["template"], {**BASE_PARAMS, **spec}, s["duration_sec"],
#                          aspect, out, theme=theme, preview=preview)
#             kind = spec["template"]
#         print(f"  scene {s['number']:>2}: {kind} ({s['duration_sec']}s)", flush=True)
#         paths.append(out)
#     return paths


# def assemble(data: dict, out_path: Path, ass_file: Path | None, style: str = "shorts",
#              preview: bool = True) -> Path:
#     out_path = Path(out_path)
#     out_path.parent.mkdir(parents=True, exist_ok=True)
#     if ass_file and not has_filter("ass"):
#         raise RuntimeError("This FFmpeg build cannot burn ASS captions (no 'ass' filter). "
#                            "Tell me, and we will draw captions with Pillow instead.")

#     seg_dir = out_path.parent / "segments" / ("preview" if preview else "full")
#     segments = build_segments(data, seg_dir, STYLES[style]["theme"], preview)

#     list_file = seg_dir / "list.txt"
#     list_file.write_text(
#         "\n".join(f"file '{p.resolve().as_posix()}'" for p in segments), encoding="utf-8")

#     cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(list_file),
#            "-i", data["audio_file"]]
#     if ass_file:
#         cmd += ["-vf", f"ass={_filter_path(ass_file)}"]
#         audio = "aresample=48000,apad"
#     if has_filter("loudnorm"):
#         audio = "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad"
#     cmd += ["-map", "0:v:0", "-map", "1:a:0", "-af", audio, "-t", f"{data['total_sec']:.2f}",
#             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
#             "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
#             "-movflags", "+faststart", str(out_path)]
#     return out_path


# def credits(data: dict) -> list[str]:
#     """Attribution lines for every stock clip used (Pexels and Pixabay ask for these)."""
#     seen = []
#     for s in data["scenes"]:
#         c = s.get("clip")
#         if c and Path(c["file"]).exists() and c["credit"] not in seen:
#             seen.append(c["credit"])
#     return seen

import subprocess
from functools import lru_cache
from itertools import accumulate
from pathlib import Path

import imageio_ffmpeg

from ..motion.render import SIZES, render_scene
from ..services.captions import STYLES
from ..services.sound import build_bed

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FPS = 30
XFADE = 0.15  # crossfade length in seconds

BASE_PARAMS = {
    "headline": "", "subline": "", "number_start": 0, "number_end": 0,
    "prefix": "", "suffix": "", "bullets": [], "labels": [], "values": [],
}


def _run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-1200:])


@lru_cache(maxsize=None)
def has_filter(name: str) -> bool:
    out = subprocess.run([FFMPEG, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    return f" {name} " in out


def _filter_path(p) -> str:
    """Make a path safe inside an FFmpeg filter string (Windows drive colons need escaping)."""
    p = Path(p).resolve()
    try:
        return p.relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return p.as_posix().replace(":", "\\:")


def _xfade_name(text: str | None) -> str:
    t = (text or "").lower()
    if "wipe" in t:
        return "wipeleft"
    if "zoom" in t:
        return "zoomin"
    if "slide" in t or "push" in t:
        return "slideleft"
    if "black" in t:
        return "fadeblack"
    return "fade"


def _stock_segment(clip_file: str, duration: float, size: tuple, out: Path) -> None:
    W, H = size
    _run([
        FFMPEG, "-y", "-loglevel", "error",
        "-stream_loop", "-1", "-i", str(clip_file),  # loops the clip if it is too short
        "-t", f"{duration:.3f}",
        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out),
    ])


def _fallback_spec(scene: dict) -> dict:
    return {"template": "title_card", "headline": scene.get("on_screen_text") or scene["title"], "subline": ""}


def build_segments(data: dict, seg_dir: Path, theme: str, preview: bool, lens: list[float]) -> list[Path]:
    aspect = data["aspect_ratio"]
    W, H = SIZES[aspect]
    if preview:
        W, H = W // 2, H // 2
    seg_dir.mkdir(parents=True, exist_ok=True)

    paths = []
    for s, length in zip(data["scenes"], lens):
        out = seg_dir / f"scene_{s['number']}.mp4"
        clip = s.get("clip")
        if clip and Path(clip["file"]).exists():
            _stock_segment(clip["file"], length, (W, H), out)
            kind = "stock"
        else:
            spec = (s.get("graphic") or {}).get("spec") or _fallback_spec(s)
            render_scene(spec["template"], {**BASE_PARAMS, **spec}, length, aspect, out,
                         theme=theme, preview=preview)
            kind = spec["template"]
        print(f"  scene {s['number']:>2}: {kind} ({length:.2f}s)", flush=True)
        paths.append(out)
    return paths


def assemble(data: dict, out_path: Path, ass_file: Path | None, style: str = "shorts",
            preview: bool = True, polish: bool = True, profile: dict | None = None) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if ass_file and not has_filter("ass"):
        raise RuntimeError("This FFmpeg build cannot burn ASS captions (no 'ass' filter). "
                           "Tell me, and we will draw captions with Pillow instead.")

    scenes, total = data["scenes"], data["total_sec"]
    n = len(scenes)
    durations = [s["duration_sec"] for s in scenes]
    starts = [0.0] + list(accumulate(durations))[:-1]

    use_xfade = polish and n > 1 and has_filter("xfade")
    pace = (profile or {}).get("pacing", {})
    d = min(pace.get("xfade_sec", XFADE), 0.4 * min(durations))
    cycle = pace.get("transitions")
    if polish and not use_xfade:
        print("  note: this FFmpeg has no 'xfade' filter, so scenes use hard cuts")
    # With crossfades each segment is extended by half a transition on each side it touches.
    lens = [dur + ((i > 0) + (i < n - 1)) * d / 2 for i, dur in enumerate(durations)] if use_xfade else durations

    seg_dir = out_path.parent / "segments" / ("preview" if preview else "full")
    segments = build_segments(data, seg_dir, STYLES[style]["theme"], preview, lens)

    inputs = []
    for p in segments:
        inputs += ["-i", str(p)]
    inputs += ["-i", data["audio_file"]]
    if polish:
        bed = build_bed(out_path.parent / "audio" / "bed.wav", total, starts[1:],
                        **(profile or {}).get("sound", {}))
        inputs += ["-i", str(bed)]

    fc = []
    if use_xfade:
        label = "[0:v]"
        for k in range(n - 1):
            out = f"[x{k + 1}]"
            # fc.append(f"{label}[{k + 1}:v]xfade=transition={_xfade_name(scenes[k].get('transition'))}"
            #           f":duration={d:.3f}:offset={max(starts[k + 1] - d / 2, 0):.3f}{out}")
            trans = cycle[k % len(cycle)] if cycle else _xfade_name(scenes[k].get("transition"))
            fc.append(f"{label}[{k + 1}:v]xfade=transition={trans}"
                      f":duration={d:.3f}:offset={max(starts[k + 1] - d / 2, 0):.3f}{out}")
            label = out
    else:
        fc.append("".join(f"[{i}:v]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vc]")
        label = "[vc]"
    tail = f"fade=t=out:st={max(total - 0.4, 0):.2f}:d=0.4"
    if ass_file:
        tail += f",ass={_filter_path(ass_file)}"
    fc.append(f"{label}{tail}[v]")

    loud = "loudnorm=I=-16:TP=-1.5:LRA=11," if has_filter("loudnorm") else ""
    fc.append(f"[{n}:a]aresample=48000,apad=whole_dur={total:.2f}[vo]")
    if polish:
        fade = f"afade=t=in:d=0.6,afade=t=out:st={max(total - 1.5, 0):.2f}:d=1.5"
        if has_filter("sidechaincompress"):
            fc.append("[vo]asplit=2[vo1][vo2]")
            fc.append(f"[{n + 1}:a]aresample=48000,{fade}[bed]")
            fc.append("[bed][vo1]sidechaincompress=threshold=0.04:ratio=8:attack=10:release=350[duck]")
            fc.append(f"[vo2][duck]amix=inputs=2:duration=first:dropout_transition=0,{loud}aresample=48000[a]")
        else:
            print("  note: no 'sidechaincompress' filter, so the music will not duck under the voice")
            fc.append(f"[{n + 1}:a]aresample=48000,volume=0.5,{fade}[bed]")
            fc.append(f"[vo][bed]amix=inputs=2:duration=first:dropout_transition=0,{loud}aresample=48000[a]")
    else:
        fc.append(f"[vo]{loud}aresample=48000[a]")

    cmd = ([FFMPEG, "-y", "-loglevel", "error"] + inputs +
           ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-t", f"{total:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", str(out_path)])
    _run(cmd)
    return out_path


def credits(data: dict) -> list[str]:
    """Attribution lines for every stock clip used (Pexels and Pixabay ask for these)."""
    seen = []
    for s in data["scenes"]:
        c = s.get("clip")
        if c and Path(c["file"]).exists() and c["credit"] not in seen:
            seen.append(c["credit"])
    return seen