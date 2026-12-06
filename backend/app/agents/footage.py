from pathlib import Path

from ..graph.video_models import ScoutPlan
from ..services.stock import download, search_clips


def pick_clip(clips: list[dict], needed_sec: float) -> dict | None:
    """Most relevant clip that is long enough; otherwise the longest one found."""
    for c in clips:
        if c["duration"] >= needed_sec:
            return c
    return max(clips, key=lambda c: c["duration"]) if clips else None


def fetch_footage(data: dict, plan: ScoutPlan, out_dir: Path) -> dict:
    portrait = data["aspect_ratio"] == "9:16"
    by_scene = {r.scene_number: r for r in plan.scenes}

    for scene in data["scenes"]:
        scene["clip"] = None
        req = by_scene.get(scene["number"])
        if not req or req.is_abstract:
            continue
        for query in req.queries:
            clip = pick_clip(search_clips(query, portrait), scene["duration_sec"])
            if clip:
                path = out_dir / f"scene_{scene['number']}.mp4"
                if not path.exists():
                    download(clip["download_url"], path)
                scene["clip"] = {**clip, "query": query, "file": str(path)}
                break
    return data