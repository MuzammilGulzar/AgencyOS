from langchain_core.messages import HumanMessage, SystemMessage

from ..core.llm import get_llm
from ..graph.video_models import Beat, BeatPlan
from ..motion.registry import describe

SYSTEM = (
    "You are a documentary editor planning the visuals for a narrated explainer. For each scene, "
    "work out what the narration is trying to EXPLAIN, then choose the visual that explains it best. "
    "Fields: role = what the beat does in the story; explains = one sentence on what the viewer should "
    "understand afterwards; claim_ids = indexes from the claim list that this beat illustrates; "
    "source_ids = always []; concrete = true only if a camera could film the thing talked about "
    "(a person, place, object, nature), false for algorithms, maths, data, ideas, history of names; "
    "tangent = true if the beat is trivia a viewer does not need to understand the topic (trademarks, "
    "ownership, biography details); ideal_visual = what you would show if anything could be drawn or "
    "animated, described in one concrete phrase (this is a wish list for future tools, be specific "
    "and honest); visual and fallback = two different names from the available list. "
    "Rules: 1. Pick visuals by purpose. Ideas and mechanisms are NOT concrete; show them with a diagram. 2. Use footage only when "
    "concrete is true. 3. Use big_number only when the narration contains a figure or year, bar_chart "
    "only with two or more figures. 4. Text cards are the weakest visual: use them only when nothing "
    "else fits. Prefer diagram for processes, mechanisms, comparisons and 'many things combine' ideas. 5. Do not put the same visual on two neighbouring scenes, except diagram. 6. Scenes are short (2 to 3.5 seconds, one sentence or less): one idea per beat, so show exactly what that sentence says. 7. Think like a cinematographer: for every beat also fill image_prompt, video_prompt, camera_movement, subject_motion, "
    "composition_lighting and sound_ambience. Keep ONE visual identity for the whole video (same lighting, colour grade and "
    "setting style) and keep connected beats visually continuous. The video prompt must describe real, natural motion. "
    "The prompts must show what the narration says, never a decorative picture. 8. Return one beat for EVERY scene listed, same scene numbers, none skipped. 9. The first scene is the hook: if anything in its sentence can be filmed "
    "(people, a place, an object), make it footage with concrete true, because the first two seconds decide whether the viewer stays; "
    "do not open on a text card. 10. Never choose a visual that only repeats the words the viewer already hears in the caption.\n11. The video is FAST and GRAPHICS-HEAVY: every scene lasts 1.5 to 3 seconds, so each beat needs exactly one clear thing to show; prefer icon_row for who/what is involved and diagram for mechanisms; use footage only for a main subject a camera can film (every other scene gets footage behind its graphic automatically). "
    "12. Use camera_movement for every beat, varied (slow push-in, pull-out, pan left, pan right) and matching the mood: push-in to focus, pull-out to reveal, pan to travel.\nAvailable visuals:\n" + describe()
)


CHUNK = 9   # scenes per model request


def _ask(scenes: list[dict], data: dict, claims: list[dict], note: str = "") -> list:
    listing = "\n".join(f"{i}. [{c['status']}] {c['text']}" for i, c in enumerate(claims)) or "(none)"
    text = "\n\n".join(
        f"Scene {s['number']} ({s['duration_sec']}s): {s['title']}\n  Narration: {s['narration']}" for s in scenes)
    return get_llm().with_structured_output(BeatPlan).invoke([
        SystemMessage(content=SYSTEM),
        HumanMessage(content=f"Video: {data.get('video_title', '')}\n\nClaims:\n{listing}\n\n{note}Scenes:\n{text}"),
    ]).beats


def default_beat(scene: dict, prev_visual: str | None) -> Beat:
    """Plain-code beat for a scene the model skipped: a diagram, or a bullet list if the last one was a diagram."""
    visual = "bullet_reveal" if prev_visual == "diagram" else "diagram"
    return Beat(scene_number=scene["number"], role="present_evidence", explains=scene["narration"],
                claim_ids=[], source_ids=[], concrete=False, tangent=False,
                ideal_visual="a simple animated graphic of what the narrator says", visual=visual,
                fallback="title_card")


def plan_beats(data: dict, claims: list[dict]) -> BeatPlan:
    """One request for the whole video. A model can run out of room and silently skip the last scenes, so the
    result is checked: the missing scenes are asked for once more, and anything still missing gets a plain beat."""
    scenes = data["scenes"]
    wanted = {s["number"] for s in scenes}
    beats: dict = {}
    for k in range(0, len(scenes), CHUNK):   # small requests: they fit every model's output limit
        part = scenes[k:k + CHUNK]
        prev = beats.get(part[0]["number"] - 1)
        note = (f"The video so far: the previous scene used the visual '{prev.visual}'. Continue it; vary the visuals.\n\n"
                if prev else "")
        for b in _ask(part, data, claims, note):
            if b.scene_number in {x["number"] for x in part}:
                beats[b.scene_number] = b
    missing = [s for s in scenes if s["number"] not in beats]
    if missing:
        print(f"          the plan skipped {len(missing)} scene(s); asking again for just those", flush=True)
        last = beats[max(n for n in beats if n < missing[0]["number"])] if any(n < missing[0]["number"] for n in beats) else None
        note = f"These scenes continue a video whose previous scene used: {last.visual}.\n\n" if last else ""
        try:
            for b in _ask(missing, data, claims, note):
                if b.scene_number in {s["number"] for s in missing}:
                    beats[b.scene_number] = b
        except Exception as e:
            print(f"          second request failed ({type(e).__name__}); using plain beats", flush=True)
    prev = None
    for s in scenes:
        if s["number"] not in beats:
            beats[s["number"]] = default_beat(s, prev)
            print(f"          scene {s['number']}: no beat from the model, using a plain one", flush=True)
        prev = beats[s["number"]].visual
    return BeatPlan(beats=[beats[s["number"]] for s in scenes])