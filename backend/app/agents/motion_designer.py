from langchain_core.messages import HumanMessage, SystemMessage

from ..core.llm import get_llm
from ..graph.video_models import MotionPlan

SYSTEM = (
    "You are a motion graphics designer. For each scene, choose ONE template and fill in its fields. "
    "Templates: "
    "- title_card: headline, subline. For introductions and key statements. "
    "- big_number: number_start and number_end (the number animates from start to end), "
    "optional prefix/suffix, headline = label under the number, subline = optional caption. "
    "- bullet_reveal: headline = heading, bullets = 2-4 short phrases of 2-6 words. "
    "- bar_chart: headline = title, labels and values (2-6 bars), suffix = unit. "
    "- cta_card: headline, subline = the button text. "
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


def design_graphics(scenes: list[dict]) -> MotionPlan:
    lines = []
    for s in scenes:
        lines.append(
            f"Scene {s['number']} ({s['duration_sec']}s): {s['title']}\n"
            f"  Narration: {s['narration']}\n"
            f"  On-screen text: {s['on_screen_text']}\n"
            f"  Visual idea: {s['visual_concept']}"
        )
    return get_llm().with_structured_output(MotionPlan).invoke(
        [SystemMessage(content=SYSTEM), HumanMessage(content="\n\n".join(lines))]
    )