from langchain_core.messages import HumanMessage, SystemMessage

from ..core.llm import get_llm
from ..graph.video_models import MotionPlan, MotionSpec

SYSTEM = (
    "You are a motion graphics designer. For each scene, choose ONE template and fill in its fields. "
    "Templates: "
    "- title_card: headline, subline. For introductions and key statements. "
    "- big_number: number_start and number_end (the number animates from start to end), "
    "optional prefix/suffix, headline = label under the number, subline = optional caption. "
    "- bullet_reveal: headline = heading, bullets = 2-4 short phrases of 2-6 words. "
    "- bar_chart: headline = title, labels and values (2-6 bars), suffix = unit. "
    "- timeline: headline = optional title; labels = 2-5 short event names (no digits) and values = the year of "
    "each, in the same order; only years the narration states. "
    "- donut: headline = optional title; labels = 2-5 slice names (no digits), values = their percentages "
    "(each stated in the narration; they must not add up to more than 100), suffix = '%'. "
    "- line_chart: headline = title; labels = x labels (steps or years), values = y figures, 3-6 points, all "
    "stated in the narration; suffix = unit. "
    "- cta_card: headline, subline = the button text; use 'Follow for more' unless the narration asks for another action. "
    "- icon_row: 1-3 big round icons, each with a 1-3 word label: items = the labels, icons = one icon name per label "
    "(factory, coin, people, building, globe, scale, up, down, lock, book, bulb, heart, shield, cart, house, clock, "
    "chart, flag, vote, person, gear, check, data, tree), layout = arrow (A leads to B), plus (A and B together) or "
    "versus (A against B; only when the narrator contrasts them), none for a single icon. Pick the icon whose picture "
    "means the label. Prefer icon_row over diagram when there are three labels or fewer. "
    "- diagram: set layout and fill items. layout=flow: items are 3-5 steps in order. layout=fan_in: items are "
    "3-5 inputs (for example 'Tree' repeated is fine if the narration says many trees) and items2 holds ONE result "
    "label. layout=compare: items = left column (first entry its title, then 2-3 points), items2 = right column "
    "the same way; headline = a short title. layout=fan_out: ONE source in items2 splits into 3-5 outputs in items "
    "(for example one dataset into many samples). layout=pick: items = 4-8 options (for example features) and "
    "items2 = the few chosen ones, copied exactly from items. Never repeat the headline in a label. "
    "EVERY SCENE IS SHORT (2 to 3.5 seconds, one sentence): use at most 3 labels in a diagram, 2 bullets, and keep the headline to 1 to 3 words. For a title_card also set icon to a picture that fits the sentence (data, tree, person, gear or check) when one does. "
    "LABELS MUST BE THE NARRATOR'S OWN WORDS: 1 to 3 words copied from THIS scene's narration. Never invent steps, "
    "results or options the narrator did not say, and never use letters or numbers like A, B, C as labels. "
    "Use compare only when the narration contrasts two things, and pick only when it chooses among options. "
    "Use a different layout from the previous diagram scene when more than one fits. Also set icon to the picture that fits (tree for decision trees, "
    "data for datasets, person, gear for a process step, check for a decision or vote) or none. Labels are 1-3 "
    "words taken from the narration, never digits. headline may be empty for flow and fan_in. "
    "STRICT: this is a fast video, a new picture every 2 to 3 seconds. Every label is a word the narrator says in THIS "
    "scene; never invent, never use a label that repeats the headline, never fill a box just to fill it. A scene with "
    "one clear thing to show gets ONE big icon, not a list. Icons must mean the label (lock for private, people for "
    "community, coin for profit); never a decorative icon. "
    "Rules: "
    "1. Use only numbers and facts that appear in the scene's narration or on-screen text. "
    "Never invent figures. Write numbers as plain digits, e.g. 19000000, not 'nineteen million'. "
    "2. Keep text short: headlines at most 8 words. "
    "3. Pick the template that best shows the idea being spoken. Vary templates between "
    "neighbouring scenes when it makes sense. "
    "4. Set unused fields to an empty string, an empty list or 0. "
    "5. Return one entry per scene, using the same scene numbers."
    "6. Use title_card for at most one scene in three, and never for two scenes with "
    "consecutive numbers. Prefer big_number, bullet_reveal or bar_chart when the "
    "narration contains a figure, a list or a comparison."
)


TEMPLATES = ("title_card", "big_number", "bullet_reveal", "bar_chart", "cta_card", "diagram",
             "timeline", "donut", "line_chart", "icon_row")


def _tpl(b) -> str:
    """Template for a beat. If footage was planned but not found, use its fallback."""
    for name in (b.visual, b.fallback):
        if name in TEMPLATES:
            return name
    return "title_card"


CHUNK = 9   # scenes per model request


def _lines(scenes: list[dict], beats: dict | None) -> str:
    out = []
    for s in scenes:
        out.append(
            f"Scene {s['number']} ({s['duration_sec']}s): {s['title']}\n"
            f"  Narration: {s['narration']}\n"
            f"  On-screen text: {s['on_screen_text']}\n"
            f"  Visual idea: {s['visual_concept']}"
            + (f"\n  REQUIRED template: {_tpl(beats[s['number']])}. Purpose: {beats[s['number']].explains}"
               if beats and s["number"] in beats else "")
        )
    return "\n\n".join(out)


def _ask(scenes: list[dict], beats: dict | None) -> list:
    return get_llm().with_structured_output(MotionPlan).invoke(
        [SystemMessage(content=SYSTEM), HumanMessage(content=_lines(scenes, beats))]).scenes


def plain_spec(scene: dict, beats: dict | None) -> MotionSpec:
    """A safe, honest graphic for a scene the model skipped: the beat's own template with no invented labels."""
    tpl = _tpl(beats[scene["number"]]) if beats and scene["number"] in beats else "title_card"
    if tpl not in ("title_card", "bullet_reveal", "diagram"):
        tpl = "title_card"
    words = [w for w in scene["narration"].replace(",", " ").split() if len(w) > 3][:3]
    return MotionSpec(scene_number=scene["number"], template="title_card" if tpl != "diagram" else "diagram",
                      headline=" ".join(words[:3]) if tpl != "diagram" else "", subline="", number_start=0,
                      number_end=0, prefix="", suffix="", bullets=[], labels=[], values=[],
                      layout="flow" if tpl == "diagram" else "none",
                      items=words[:2] if tpl == "diagram" else [], items2=[], icon="none")


def design_graphics(scenes: list[dict], beats: dict | None = None) -> MotionPlan:
    """One request. A model can run out of room and skip the last scenes, so the result is checked: missing
    scenes are asked for once more, and anything still missing gets a plain graphic made in code."""
    wanted = {s["number"] for s in scenes}
    got = {}
    for k in range(0, len(scenes), CHUNK):   # small requests: they fit every model's output limit
        part = scenes[k:k + CHUNK]
        for m in _ask(part, beats):
            if m.scene_number in {x["number"] for x in part}:
                got[m.scene_number] = m
    missing = [s for s in scenes if s["number"] not in got]
    if missing:
        print(f"          the design skipped {len(missing)} scene(s); asking again for just those", flush=True)
        try:
            for m in _ask(missing, beats):
                if m.scene_number in {s["number"] for s in missing}:
                    got[m.scene_number] = m
        except Exception as e:
            print(f"          second request failed ({type(e).__name__}); using plain graphics", flush=True)
    plain = set()
    for s in scenes:
        if s["number"] not in got:
            plain.add(s["number"])
            got[s["number"]] = plain_spec(s, beats)
            print(f"          scene {s['number']}: no design from the model, using a plain one", flush=True)
    plan = MotionPlan(scenes=[got[s["number"]] for s in scenes])
    if beats:  # the planner already chose by purpose; do not let the designer drift back to text cards
        for spec in plan.scenes:
            if spec.scene_number in beats and spec.scene_number not in plain:
                spec.template = _tpl(beats[spec.scene_number])
    return plan