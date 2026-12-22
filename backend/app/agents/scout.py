from langchain_core.messages import HumanMessage, SystemMessage

from ..core.llm import get_llm
from ..graph.video_models import ClipRequest, ScoutPlan

SYSTEM = (
    "You are a footage scout for a video editor. For each scene, write search queries for a "
    "stock footage site (Pexels or Pixabay). Rules: "
    "1. Stock sites hold real-world footage: people, places, objects, nature, technology in use. "
    "Every query must describe something a camera can actually film. "
    "2. Queries are 1-4 plain words, the kind used in stock tags, e.g. 'self driving car', "
    "'doctor looking at scan', 'person typing laptop'. Give 2-3 per scene, most specific first. "
    "3. Never search for text, numbers, logos, brand names or abstract terms like 'parameters' "
    "or 'neural network'; they return unrelated results. "
    "4. If a scene is about math, data, diagrams or screens and cannot be filmed, set "
    "is_abstract to true. Do not force a bad query. "
    "5. Use different subjects in neighbouring scenes. "
    "6. Return one entry per scene, using the same scene numbers."
    "7. Queries must literally show what the visual concept describes. Do not use loose "
    "metaphors. If the closest real footage would be only loosely related, set is_abstract to true."
)


def plan_footage(data: dict) -> ScoutPlan:
    lines = []
    for s in data["scenes"]:
        lines.append(
            f"Scene {s['number']} ({s['duration_sec']}s): {s['title']}\n"
            f"  Visual: {s['visual_concept']}\n"
            f"  Narration: {s['narration']}"
        )
    return get_llm().with_structured_output(ScoutPlan).invoke(
        [SystemMessage(content=SYSTEM), HumanMessage(content="\n".join(lines))]
    )

def plan_footage_for(data: dict, beats: list) -> ScoutPlan:
    """Search stock only for beats the planner gave `footage`; every other scene is marked abstract."""
    want = {b.scene_number: b for b in beats if b.visual == "footage"}
    out = [ClipRequest(scene_number=s["number"], queries=[], is_abstract=True)
           for s in data["scenes"] if s["number"] not in want]
    if want:
        sub = {**data, "scenes": [dict(s, visual_concept=f"{s['visual_concept']} | Must show: "
                                       f"{want[s['number']].explains}")
                                  for s in data["scenes"] if s["number"] in want]}
        out += plan_footage(sub).scenes
    return ScoutPlan(scenes=sorted(out, key=lambda r: r.scene_number))