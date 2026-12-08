# from langchain_core.messages import HumanMessage, SystemMessage

# from ..core.llm import get_llm
# from ..graph.state import State
# from ..graph.video_models import Packaging

# SYSTEM = (
#     "You are a YouTube growth strategist. Write the packaging for a video from its script. "
#     "Rules: "
#     "1. Titles must be curiosity-driven but honest. Never promise anything the script "
#     "does not deliver, and never invent numbers or claims. "
#     "2. Put the main keyword near the start of each title. "
#     "3. The thumbnail concept must be one simple, high-contrast image with at most 2-4 words "
#     "of text. "
#     "4. For short videos, include #Shorts in the hashtags and keep titles under 60 characters. "
#     "5. The pinned comment should be a question that gets people replying."
# )


# def package(topic: str, kind: str, script: str) -> Packaging:
#     return get_llm().with_structured_output(Packaging).invoke(
#         [
#             SystemMessage(content=SYSTEM),
#             HumanMessage(content=f"Topic: {topic}\nFormat: {kind} video\n\nScript:\n{script}"),
#         ]
#     )


# def render_markdown(p: Packaging, kind: str) -> str:
#     lines = [f"# Packaging ({kind})", "", "## Title options"]
#     lines += [f"{i}. {t}" for i, t in enumerate(p.titles, 1)]
#     lines += [
#         "",
#         "## Description",
#         p.description,
#         "",
#         f"**Tags:** {', '.join(p.tags)}",
#         f"**Hashtags:** {' '.join(p.hashtags)}",
#         "",
#         "## Thumbnail",
#         f"- **Concept:** {p.thumbnail_concept}",
#         f"- **Text:** {p.thumbnail_text}",
#         "",
#         "## Pinned comment",
#         p.pinned_comment,
#     ]
#     return "\n".join(lines)


# def packager(state: State) -> dict:
#     out = {}
#     for kind in ("long", "short"):
#         script = state.get(f"{kind}_script")
#         if script:
#             out[kind] = package(state["topic"], kind, script)
#     return {"packaging": out}

from langchain_core.messages import HumanMessage, SystemMessage

from ..core.llm import get_llm
from ..graph.state import State
from ..graph.video_models import Packaging

SYSTEM = (
    "You are a YouTube growth strategist. Write the packaging for a video from its script. "
    "Rules: "
    "1. Titles must be curiosity-driven but honest. Never promise anything the script does not "
    "deliver, and never invent numbers or claims. "
    "2. Put the main keyword near the start of each title. "
    "3. The thumbnail concept must be one simple, high-contrast image with at most 2-4 words of text. "
    "4. For short videos, include #Shorts in the hashtags and keep titles under 60 characters. "
    "5. The pinned comment should be a question that gets people replying. "
    "6. Never state a video length in a title or description unless it matches the given duration. "
    "7. Do not claim the video covers math, proofs or details the script does not contain."
)


def package(topic: str, kind: str, script: str, duration: float | None = None) -> Packaging:
    info = f"\nActual duration: {duration:.0f} seconds" if duration else ""
    return get_llm().with_structured_output(Packaging).invoke(
        [
            SystemMessage(content=SYSTEM),
            HumanMessage(content=f"Topic: {topic}\nFormat: {kind} video{info}\n\nScript:\n{script}"),
        ]
    )


def render_markdown(p: Packaging, kind: str) -> str:
    lines = [f"# Packaging ({kind})", "", "## Title options"]
    lines += [f"{i}. {t}" for i, t in enumerate(p.titles, 1)]
    lines += [
        "",
        "## Description",
        p.description,
        "",
        f"**Tags:** {', '.join(p.tags)}",
        f"**Hashtags:** {' '.join(p.hashtags)}",
        "",
        "## Thumbnail",
        f"- **Concept:** {p.thumbnail_concept}",
        f"- **Text:** {p.thumbnail_text}",
        "",
        "## Pinned comment",
        p.pinned_comment,
    ]
    return "\n".join(lines)


def packager(state: State) -> dict:
    out = {}
    for kind in ("long", "short"):
        script = state.get(f"{kind}_script")
        if script:
            out[kind] = package(state["topic"], kind, script)
    return {"packaging": out}