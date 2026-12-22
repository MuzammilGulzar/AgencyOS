"""The production script: one machine-readable JSON file for the whole video.

Everything the later stages decided is gathered here, scene by scene, with narration, visuals, motion and audio in
separate fields so any downstream tool (a human editor, an image or video generator, a different renderer) can use
it without knowing how this pipeline stores its state. No model request: it only reads what already exists.
"""
import json
from pathlib import Path

STAGE = {  # beat role -> where it sits in the Short's story shape
    "hook": "HOOK", "establish_place": "CONTEXT", "introduce_concept": "CONTEXT", "transition": "CONTEXT",
    "explain_process": "REVELATION", "show_statistic": "REVELATION", "show_comparison": "REVELATION",
    "show_timeline": "REVELATION", "present_evidence": "REVELATION", "emotional_impact": "PAYOFF",
    "conclusion": "ENDING",
}


def _camera(scene: dict, spec: dict | None) -> str:
    if scene.get("clip"):
        return "stock footage cropped to 9:16, quick punch-in at the cut, then a slow drift"
    return "quick punch-in at the start of the scene, then a slow push; the graphic animates on the spoken words"


def build_sheet(data: dict, beats: dict, style: dict, topic: str, report: dict | None = None) -> dict:
    s = style.get("script", {})
    claims = (report or {}).get("claims", [])
    scenes = []
    for sc in data["scenes"]:
        b = beats.get(sc["number"])
        spec = (sc.get("graphic") or {}).get("spec")
        clip = sc.get("clip")
        kind = "footage" if clip else (spec or {}).get("template", "title_card")
        scenes.append({
            "number": sc["number"],
            "timestamp": {"start_sec": sc["start_sec"], "end_sec": sc["end_sec"]},
            "duration_sec": sc["duration_sec"],
            "story_stage": STAGE.get(getattr(b, "role", ""), "REVELATION"),
            "narration": sc["narration"],
            "visual": {
                "type": kind,
                "description": sc.get("visual_concept", ""),
                "location": sc.get("location", ""),
                "explains": getattr(b, "explains", ""),
                "ideal_visual": getattr(b, "ideal_visual", ""),
                "footage": ({"provider": clip["provider"], "query": clip.get("query"), "credit": clip.get("credit")}
                            if clip else None),
                "ai_prompt": f"{sc.get('visual_concept', '')} Style: {data.get('visual_style', '')}".strip(),
            },
            "motion": {
                "camera": _camera(sc, spec),
                "graphic": ({k: spec[k] for k in ("template", "layout", "headline", "subline", "items", "items2",
                                                    "bullets", "labels", "values", "icon", "number_end") if k in spec}
                            if spec else None),
                "step_times_sec": (spec or {}).get("cues", []) + (spec or {}).get("cues2", []),
            },
            "on_screen_text": sc.get("on_screen_text", ""),
            "audio": {"music_sfx": sc.get("music_sfx", ""), "mood": sc.get("mood", "")},
            "transition": sc.get("transition", ""),
            "claim_ids": list(getattr(b, "claim_ids", []) or []),
            "source_ids": list(getattr(b, "source_ids", []) or []),
        })
    sheet = {
        "meta": {
            "topic": topic, "title": data.get("video_title", topic), "format": data.get("format", "short"),
            "aspect_ratio": data.get("aspect_ratio", "9:16"), "language": style.get("language", "en"),
            "tone": s.get("tone", ""), "audience": s.get("audience", ""),
            "total_sec": data.get("total_sec"), "scene_count": len(scenes),
            "visual_style": data.get("visual_style", ""),
        },
        "fact_check": (report or {}).get("counts", {}),
        "scenes": scenes,
    }
    return sheet


def validate_sheet(sheet: dict) -> list[str]:
    """Problems that would break a downstream tool: empty fields, gaps or overlaps in time."""
    bad, prev_end = [], 0.0
    for sc in sheet["scenes"]:
        n = sc["number"]
        if not sc["narration"].strip():
            bad.append(f"scene {n}: empty narration")
        if sc["duration_sec"] <= 0:
            bad.append(f"scene {n}: duration {sc['duration_sec']}")
        if abs(sc["timestamp"]["start_sec"] - prev_end) > 0.06:
            bad.append(f"scene {n}: starts at {sc['timestamp']['start_sec']} but the previous scene ends at {prev_end}")
        prev_end = sc["timestamp"]["end_sec"]
    total = sheet["meta"].get("total_sec")
    if total and abs(prev_end - total) > 0.1:
        bad.append(f"the scenes end at {prev_end}s but the total is {total}s")
    return bad


def write_sheet(path: Path, sheet: dict) -> None:
    Path(path).write_text(json.dumps(sheet, indent=2, ensure_ascii=False), encoding="utf-8")