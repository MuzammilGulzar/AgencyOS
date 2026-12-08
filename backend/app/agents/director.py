from langchain_core.messages import HumanMessage, SystemMessage

from ..core.llm import get_llm
from ..graph.state import State
from ..graph.video_models import ASPECT_RATIO, Storyboard

SCENE_COUNT = {"long": "8 to 14", "short": "10 to 14"}

PACING = {
    "long": "Each scene is one major idea, so scenes can run 20-60 seconds.",
    "short": (
        "This is a fast-paced short. Cut the script into beats: each scene covers one short "
        "phrase or sentence of about 5-9 spoken words (2-4 seconds). Split only at sentence or "
        "clause boundaries, never in the middle of a phrase, and keep the original order. "
        "Vary the visual idea between neighbouring scenes."
    ),
}

SYSTEM = (
    "You are a film director. Turn the video script into a storyboard. "
    "Rules: "
    "1. Cover the whole script from start to finish, in order. Every spoken line must appear "
    "in exactly one scene, copied word for word into 'narration'. Do not rewrite or add spoken lines. "
    "2. Bracketed cues like [VISUAL: ...] or [ON-SCREEN TEXT: ...] are hints, not narration. "
    "Use them to shape visual_concept and on_screen_text, and keep them out of narration. "
    "3. Make the locations and visuals concrete and filmable, not abstract. "
    "4. Choose one consistent visual_style for the whole video. "
    "5. Do not invent facts that are not in the script. "
    "6. Never put a number, date, statistic, percentage or quotation into visual_concept or "
    "on_screen_text unless it appears in that scene's own narration."
)


# def direct(topic: str, kind: str, script: str) -> Storyboard:
#     return get_llm().with_structured_output(Storyboard).invoke(
#         [
#             SystemMessage(content=SYSTEM),
#             HumanMessage(
#                 content=(
#                     f"Topic: {topic}\n"
#                     f"Format: {kind} video, aspect ratio {ASPECT_RATIO[kind]}\n"
#                     f"Number of scenes: {SCENE_COUNT[kind]}\n"
#                     f"Pacing: {PACING[kind]}\n\n"
#                     f"Script:\n{script}"
#                 )
#             ),
#         ]
#     )

def direct(topic: str, kind: str, script: str, style_pacing: dict | None = None) -> Storyboard:
    count, pacing = SCENE_COUNT[kind], PACING[kind]
    if style_pacing:
        count = style_pacing["scenes"]
        pacing = (
            f"Each scene covers one point of about {style_pacing['beat_words']} spoken words "
            "(3-6 seconds). Split only at sentence or clause boundaries, keep the original order, "
            "and vary the visual idea between neighbouring scenes."
        )
    return get_llm().with_structured_output(Storyboard).invoke(
        [
            SystemMessage(content=SYSTEM),
            HumanMessage(
                content=(
                    f"Topic: {topic}\n"
                    f"Format: {kind} video, aspect ratio {ASPECT_RATIO[kind]}\n"
                    f"Number of scenes: {count}\n"
                    f"Pacing: {pacing}\n\n"
                    f"Script:\n{script}"
                )
            ),
        ]
        )

def director(state: State) -> dict:
    boards = {}
    for kind in ("long", "short"):
        script = state.get(f"{kind}_script")
        if script:
            boards[kind] = direct(state["topic"], kind, script)
    return {"storyboards": boards}