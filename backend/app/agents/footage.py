import os
import re
from pathlib import Path

from pydantic import BaseModel, Field

from ..graph.video_models import ScoutPlan
from ..services.stock import download, search_clips

# FOOTAGE_RERANK=llm  (default) ONE model request looks at every candidate clip for every scene and picks, or rejects reads each candidate's tags and picks the best, or rejects all.
# FOOTAGE_RERANK=tags no model call; keeps a clip only if its tags clearly match the search words.
RERANK = os.getenv("FOOTAGE_RERANK", "llm").lower()
MAX_CANDIDATES = 6

STOP = set("""a an the of in on at to for with and or is are be it this that from by as into over under up
down out very more most video footage stock clip shot view hd 4k background concept abstract""".split())


class ScenePick(BaseModel):
    scene: int = Field(..., description="The scene number")
    best: int = Field(..., description="Index of the best clip for that scene, or -1 if none fits")


class PickList(BaseModel):
    picks: list[ScenePick]


class ClipChoice(BaseModel):
    best: int = Field(..., description="Index of the best clip, or -1 if none of them fits")
    reason: str = Field(..., description="One short sentence")


def toks(text: str) -> set[str]:
    words = re.findall(r"[a-z]+", (text or "").lower())
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words if w not in STOP and len(w) > 2}


def tag_score(clip: dict, queries: list[str], scene_text: str) -> int:
    tags = toks(clip.get("tags", ""))
    q = set().union(*(toks(x) for x in queries)) if queries else set()
    return 2 * len(tags & q) + len(tags & toks(scene_text))


def pick_clip(clips: list[dict], needed_sec: float) -> dict | None:
    """Kept for compatibility: first clip that is long enough, else the longest."""
    for c in clips:
        if c["duration"] >= needed_sec:
            return c
    return max(clips, key=lambda c: c["duration"]) if clips else None


def _llm_pick(scene: dict, explains: str, cands: list[dict]) -> int:
    from langchain_core.messages import HumanMessage, SystemMessage
    from ..core.llm import get_llm
    listing = "\n".join(f"{i}. tags: {c.get('tags') or '(none)'} | {c['duration']}s | searched for: {c['query']}"
                        for i, c in enumerate(cands))
    choice = get_llm().with_structured_output(ClipChoice).invoke([
        SystemMessage(content=(
            "You choose stock footage for one scene of an explainer video. Pick a clip only if a viewer "
            "would find it sensible while hearing this narration: the main subject must match what is "
            "being talked about. Reject clips that are only loosely related, show a different subject, or "
            "would need a metaphor to make sense. If unsure, answer -1. A diagram will be used instead.")),
        HumanMessage(content=(f"Narration: {scene['narration']}\nWhat the viewer should understand: "
                              f"{explains or scene['title']}\n\nClips:\n{listing}")),
    ])
    return choice.best if 0 <= choice.best < len(cands) else -1


def candidates(scene: dict, req, explains: str, portrait: bool) -> list[dict]:
    """Search every query for one scene and rank the clips by how well their tags match."""
    cands, seen = [], set()
    for query in req.queries:
        for c in search_clips(query, portrait):
            if c["id"] not in seen:
                seen.add(c["id"])
                cands.append({**c, "query": query})
    text = f"{scene['title']} {scene['narration']} {explains}"
    for c in cands:
        c["score"] = tag_score(c, req.queries, text)
    # relevance first, then long enough, then the site's own order (vertical clips come first)
    return sorted(cands, key=lambda c: (-c["score"], c["duration"] < scene["duration_sec"]))


def _llm_pick_all(work: list) -> dict[int, int]:
    """One request for the whole video: for every scene, which candidate clip shows what is being said?"""
    from langchain_core.messages import HumanMessage, SystemMessage
    from ..core.llm import get_llm
    blocks = []
    for scene, explains, top in work:
        listing = "\n".join(f"  {i}. tags: {c.get('tags') or '(none)'} | searched for: {c['query']}" for i, c in enumerate(top))
        blocks.append(f"Scene {scene['number']}\n  Narration: {scene['narration']}\n  Shows: {explains or scene['title']}\n{listing}")
    out = get_llm().with_structured_output(PickList).invoke([
        SystemMessage(content=(
            "You choose stock footage for scenes of a short explainer video. For each scene pick the clip whose MAIN "
            "subject is what the narrator is talking about at that moment, so a viewer would nod. Reject (-1) clips "
            "that are only loosely related, show a different object, or need a metaphor to make sense: a diagram will "
            "be used instead. Wrong footage is worse than no footage. Answer for every scene.")),
        HumanMessage(content="\n\n".join(blocks)),
    ])
    return {p.scene: p.best for p in out.picks}


def choose(scene: dict, req, explains: str, portrait: bool) -> dict | None:
    cands = candidates(scene, req, explains, portrait)
    if RERANK == "llm" and cands:
        top = cands[:MAX_CANDIDATES]
        try:
            i = _llm_pick(scene, explains, top)
            return top[i] if i >= 0 else None
        except Exception as e:  # the model is flaky at times: fall back to the strict tag rule
            print(f"          footage rerank failed ({type(e).__name__}); using tags only", flush=True)
    best = cands[0] if cands else None
    return best if best and best["score"] >= 4 else None


def fetch_footage(data: dict, plan: ScoutPlan, out_dir: Path, beats: dict | None = None) -> dict:
    portrait = data["aspect_ratio"] == "9:16"
    by_scene = {r.scene_number: r for r in plan.scenes}
    work, ranked = [], {}
    for scene in data["scenes"]:
        scene["clip"] = None
        req = by_scene.get(scene["number"])
        if not req or req.is_abstract or not req.queries:
            continue
        explains = beats[scene["number"]].explains if beats and scene["number"] in beats else ""
        cands = candidates(scene, req, explains, portrait)
        ranked[scene["number"]] = (scene, cands)
        if cands:
            work.append((scene, explains, cands[:MAX_CANDIDATES]))

    picks: dict[int, int] | None = None
    if RERANK == "llm" and work:
        try:
            picks = _llm_pick_all(work)
        except Exception as e:  # the model is flaky at times: fall back to the strict tag rule
            print(f"          footage rerank failed ({type(e).__name__}); using tags only", flush=True)

    used: set = set()   # one clip is shown once per video: a repeat looks like a mistake
    for number, (scene, cands) in ranked.items():
        clip = None
        if picks is not None:
            i = picks.get(number, -1)
            top = cands[:MAX_CANDIDATES]
            clip = top[i] if 0 <= i < len(top) else None
        elif cands and cands[0]["score"] >= 4:
            clip = cands[0]
        if clip and clip["id"] in used:
            print(f"          scene {number}: that clip is already used, using a graphic instead", flush=True)
            clip = None
        elif clip:
            used.add(clip["id"])
        if clip:
            path = out_dir / f"scene_{number}.mp4"
            if not path.exists():
                download(clip["download_url"], path)
            scene["clip"] = {**clip, "file": str(path)}
        else:
            print(f"          scene {number}: no clip fits, using a graphic instead", flush=True)
    return data


# ---------------------------------------------------------------------------------------------------- backdrops
# Every scene that is not clean footage still gets moving footage BEHIND its graphic, chosen from the director's
# setting (location, visual concept, mood) for that part of the story. Consecutive pieces of the same storyboard
# scene share one clip and continue it, so the backdrop flows instead of jumping.

def scene_groups(data: dict) -> list[dict]:
    groups = []
    for s in data["scenes"]:
        key = (s.get("title"), s.get("location"))
        if groups and groups[-1]["key"] == key:
            groups[-1]["scenes"].append(s)
        else:
            groups.append({"key": key, "scenes": [s]})
    for i, g in enumerate(groups, 1):
        g["id"] = i
        g["start"] = g["scenes"][0]["start_sec"]
        g["end"] = g["scenes"][-1]["end_sec"]
    return groups


def choose_groups(groups: list[dict], by_beat: dict, max_share: float = 0.5, min_need: int = 2) -> list[dict]:
    """Which parts of the story get backdrop footage at all. Chosen by NEED (the beat planner's own notes: can a
    camera film this? is it the hook or an emotional moment?), never by default. Nothing is downloaded for the rest."""
    from ..services.flow import footage_need
    total = sum(g["end"] - g["start"] for g in groups) or 1.0
    scored = []
    for g in groups:
        need = max((footage_need(by_beat.get(s["number"])) for s in g["scenes"]), default=0)
        g["need"] = need
        scored.append((need, g))
    chosen, used = [], 0.0
    for need, g in sorted(scored, key=lambda x: (-x[0], x[1]["start"])):
        dur = g["end"] - g["start"]
        if need < min_need or (chosen and used + dur > max_share * total):
            continue
        chosen.append(g)
        used += dur
    return sorted(chosen, key=lambda g: g["start"])


def _fallback_queries(location: str) -> list[str]:
    words = [w for w in re.findall(r"[a-z]+", (location or "").lower()) if w not in STOP and len(w) > 2]
    return [" ".join(words[:3])] if words else []


def plan_backdrops(data: dict, groups: list[dict], topic: str) -> ScoutPlan:
    """One request: search words for the footage behind every part of the story."""
    from langchain_core.messages import HumanMessage, SystemMessage
    from ..core.llm import get_llm
    from ..graph.video_models import ClipRequest
    blocks = []
    for g in groups:
        s = g["scenes"][0]
        blocks.append(f"Part {g['id']} ({g['end'] - g['start']:.0f}s), mood {s.get('mood', '')}\n"
                      f"  Setting: {s.get('location', '')}\n  Visual idea: {s.get('visual_concept', '')}\n"
                      f"  Narration: {' '.join(x['narration'] for x in g['scenes'])}")
    sysmsg = (
        "You are a documentary footage scout. For every part of a short video choose stock-footage search "
        "queries for MOVING BACKGROUND footage that sits behind animated graphics. It must fit the topic and the "
        "mood, show something real a camera can film (people at work, places, objects, crowds, nature, machines, "
        "city life) and be visually calm enough for text on top. Give 3 queries per part, most specific first, "
        "1 to 4 plain words each, the kind used in stock tags ('factory workers', 'city street crowd'). Never "
        "search for text, numbers, logos or abstract ideas. Different parts use different subjects. "
        "is_abstract = true only if nothing real fits. Use scene_number = the part number.")
    plan = get_llm().with_structured_output(ScoutPlan).invoke(
        [SystemMessage(content=sysmsg), HumanMessage(content=f"Video topic: {topic}\n\n" + "\n\n".join(blocks))])
    have = {r.scene_number for r in plan.scenes}
    extra = [ClipRequest(scene_number=g["id"], queries=_fallback_queries(g["scenes"][0].get("location", "")),
                         is_abstract=False) for g in groups if g["id"] not in have]
    return ScoutPlan(scenes=list(plan.scenes) + extra)


def playable(path: Path) -> bool:
    """True when the file is big enough and ffmpeg can decode its first frame."""
    import subprocess

    import imageio_ffmpeg
    try:
        if Path(path).stat().st_size < 30_000:
            return False
        r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(path), "-frames:v", "1", "-f", "null", "-"],
                           capture_output=True, timeout=60)
        return r.returncode == 0
    except Exception:
        return False


def fetch_backdrops(data: dict, plan: ScoutPlan, groups: list[dict], out_dir: Path, dim: float = 0.5) -> dict:
    portrait = data["aspect_ratio"] == "9:16"
    by_id = {r.scene_number: r for r in plan.scenes}
    used = {s["clip"]["id"] for s in data["scenes"] if s.get("clip")}
    for s in data["scenes"]:
        s["bg"] = None
    for g in groups:
        req = by_id.get(g["id"])
        queries = list(req.queries) if req and not req.is_abstract else []
        if not queries:
            continue
        cands = []
        for q in queries:
            try:
                for c in search_clips(q, portrait, small=True):
                    if c["id"] not in used and all(c["id"] != x["id"] for x in cands):
                        cands.append({**c, "query": q})
            except Exception as e:
                print(f"          backdrop search '{q}' failed ({type(e).__name__})", flush=True)
        text = " ".join(x["narration"] for x in g["scenes"]) + " " + (g["scenes"][0].get("location") or "")
        for c in cands:
            c["score"] = tag_score(c, queries, text)
        good = sorted([c for c in cands if c["score"] >= 2], key=lambda c: (-c["score"], c["duration"] < 6))
        if not good:
            print(f"          part {g['id']}: no backdrop clip fits", flush=True)
            continue
        path = out_dir / f"bg_{g['id']}.mp4"
        clip = None
        for cand in good[:3]:   # the first clip that downloads AND decodes
            try:
                if not (path.exists() and playable(path)):
                    download(cand["download_url"], path)
                if playable(path):
                    clip = cand
                    break
                print(f"          part {g['id']}: clip {cand['id']} downloaded but cannot be decoded, trying the next", flush=True)
            except Exception as e:
                print(f"          part {g['id']}: backdrop download failed ({type(e).__name__}: {e})", flush=True)
        if clip is None:
            path.unlink(missing_ok=True)
            continue
        print(f"          part {g['id']}: backdrop '{clip['query']}' -> clip {clip['id']}", flush=True)
        used.add(clip["id"])
        span = max(float(clip.get("duration") or 8) - 1.0, 2.0)
        for s in g["scenes"]:   # each piece continues where the previous one stopped
            s["bg"] = {"file": str(path), "start": round((s["start_sec"] - g["start"]) % span, 2), "dim": dim,
                       "id": clip["id"], "credit": clip["credit"], "query": clip["query"]}
    n_bg = sum(1 for s in data["scenes"] if s.get("bg"))
    print(f"          backdrops: {n_bg}/{len(data['scenes'])} scenes have a usable clip behind them", flush=True)
    return data