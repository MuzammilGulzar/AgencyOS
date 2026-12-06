from langchain_core.messages import HumanMessage, SystemMessage

from ..core.llm import get_llm
from ..graph.state import State
from ..graph.video_models import ASPECT_RATIO, ShotList, Storyboard

SYSTEM = (
    "You are a cinematographer. For every scene in the storyboard, design the camera work. "
    "Rules: "
    "1. Return shots for every scene, using the same scene numbers. "
    "2. Give 1 to 2 shots per scene for long videos and exactly 1 for short videos. "
    "3. Keep one consistent look across the whole video: the same lighting family and color palette, "
    "following the storyboard's visual style. "
    "4. For 9:16 vertical video, frame for phones: subject centered, close framing, "
    "and keep the bottom fifth clear for captions. For 16:9, use the full width. "
    "5. Every image_prompt must be self-contained and describe subject, setting, lighting, "
    "lens look and style in full. Never write 'same as before' or refer to other shots. "
    "6. Never ask the image generator to render readable text, numbers, letters or logos. "
    "On-screen text is added later in editing, so describe the visual without it. "
    "Do not mention the aspect ratio inside image_prompt. "
    "7. Do not use the same shot type or camera angle in two neighbouring scenes, "
    "so the video keeps a visual rhythm."
)

def brief(board: Storyboard) -> str:
    lines = [f"Video: {board.video_title}", f"Visual style: {board.visual_style}", ""]
    for s in board.scenes:
        lines.append(
            f"Scene {s.number} - {s.title}\n"
            f"  Location: {s.location}\n"
            f"  Visual: {s.visual_concept}\n"
            f"  Mood: {s.mood}"
        )
    return "\n".join(lines)


def shoot(kind: str, board: Storyboard) -> ShotList:
    return get_llm().with_structured_output(ShotList).invoke(
        [
            SystemMessage(content=SYSTEM),
            HumanMessage(content=f"Aspect ratio: {ASPECT_RATIO[kind]}\n\n{brief(board)}"),
        ]
    )


def cinematographer(state: State) -> dict:
    shot_lists = {
        kind: shoot(kind, board) for kind, board in state.get("storyboards", {}).items()
    }
    return {"shot_lists": shot_lists}