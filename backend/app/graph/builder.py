from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from ..agents.cinematographer import cinematographer
from ..agents.director import director
from ..agents.producer import producer
from ..agents.packager import packager

from ..core.llm import get_llm, text_of
from ..tools import gather_sources
from .state import Plan, Review, State


def researcher(state: State) -> dict:
    raw = gather_sources(state["topic"])
    if not raw:
        return {"research": ""}
    notes = text_of(
        get_llm().invoke(
            [
                SystemMessage(
                    content=(
                        "Condense the sources into factual bullet notes, at most 250 words. "
                        "Mention the source name for each fact. Do not invent facts."
                    )
                ),
                HumanMessage(content=f"Topic: {state['topic']}\n\nSources:\n{raw}"),
            ]
        )
    )
    return {"research": notes}


def planner(state: State) -> dict:
    plan = get_llm().with_structured_output(Plan).invoke(
        [
            SystemMessage(content="Create a blog plan with 5-7 sections on the following topic."),
            HumanMessage(
                content=f"Topic: {state['topic']}\n\nResearch notes:\n{state.get('research', '')}"
            ),
        ]
    )
    return {"plan": plan}


def fanout(state: State):
    return [
        Send(
            "writer",
            {
                "task": task,
                "topic": state["topic"],
                "plan": state["plan"],
                "research": state.get("research", ""),
            },
        )
        for task in state["plan"].tasks
    ]


def writer(payload: dict) -> dict:
    task = payload["task"]
    plan = payload["plan"]

    section_md = text_of(
        get_llm().invoke(
            [
                SystemMessage(content="Write one clean Markdown section. Use the research notes for facts."),
                HumanMessage(
                    content=(
                        f"Blog: {plan.blog_title}\n"
                        f"Topic: {payload['topic']}\n\n"
                        f"Section: {task.title}\n"
                        f"Brief: {task.brief}\n\n"
                        f"Research notes:\n{payload['research']}\n\n"
                        "Return only the section content in Markdown."
                    )
                ),
            ]
        )
    )


def merge(state: State) -> dict:
    ordered = sorted(state["sections"], key=lambda s: s["id"])
    body = "\n\n".join(s["md"] for s in ordered).strip()
    return {"draft": f"# {state['plan'].blog_title}\n\n{body}\n"}


def reviewer(state: State) -> dict:
    review = get_llm().with_structured_output(Review).invoke(
        [
            SystemMessage(
                content=(
                    "You are a strict blog editor. Check clarity, flow, repetition between "
                    "sections and factual consistency. Approve only if no major fixes are needed."
                )
            ),
            HumanMessage(content=state["draft"]),
        ]
    )
    return {"review": review}


def route_to_scripts(state: State):
    wanted = state.get("formats", [])
    nodes = []
    if "long" in wanted:
        nodes.append("long_script_writer")
    if "short" in wanted:
        nodes.append("short_script_writer")
    return nodes or END


def route_after_review(state: State):
    return route_to_scripts(state) if state["review"].approved else "editor"

def editor(state: State) -> dict:
    revised = text_of(
        get_llm().invoke(
            [
                SystemMessage(
                    content=(
                        "Revise the blog using the feedback. Keep the Markdown structure and the "
                        "title. Return the full revised blog only."
                    )
                ),
                HumanMessage(
                    content=f"Feedback:\n{state['review'].feedback}\n\nBlog:\n{state['draft']}"
                ),
            ]
        )
    )
    return {"draft": revised}

def long_script_writer(state: State) -> dict:
    script = text_of(
        get_llm().invoke(
            [
                SystemMessage(
                    content=(
                        "You write scripts for long-form YouTube videos. HARD LIMIT: the script must be "
                        "between 1100 and 1400 words. Never exceed 1400 words. Turn the blog into a script that "
                        "sounds spoken, not written: short sentences, direct address ('you'), "
                        "conversational. Structure: a hook for the first 15 seconds, a quick "
                        "intro of what the viewer will learn, one segment per major idea with "
                        "smooth transitions, a short recap, and a call to action. Add "
                        "[VISUAL: ...] cues for on-screen graphics or B-roll. Keep every fact "
                        "from the blog accurate. Do not add claims, numbers or comparisons that are not "
                        "in the blog. If the blog has more ideas than fit, cover the most important "
                        "ones and skip the rest. Return only the script in Markdown."
                    )
                ),
                HumanMessage(content=f"Topic: {state['topic']}\n\nBlog:\n{state['draft']}"),
            ]
        )
    )
    return {"long_script": script}


def short_script_writer(state: State) -> dict:
    script = text_of(
        get_llm().invoke(
            [
                SystemMessage(
                    content=(
                        "You write scripts for vertical short videos for YouTube Shorts and Reels. "
                        "HARD LIMIT: 80 to 110 words total, never more than 110. Pick the single "
                        "most interesting idea from the blog. Structure: a hook in the first "
                        "3 seconds that makes people stop scrolling, then 2-3 fast beats "
                        "explaining the idea, then a one-line call to action. Add "
                        "[ON-SCREEN TEXT: ...] cues. Keep facts accurate. Do not add claims that are not in "
                        "the blog. Return only the script in Markdown."
                    )
                ),
                HumanMessage(content=f"Topic: {state['topic']}\n\nBlog:\n{state['draft']}"),
            ]
        )
    )
    return {"short_script": script}

def route_after_scripts(state: State):
    return "director" if state.get("video_plan") else END

def build_graph():
    g = StateGraph(State)
    g.add_node("researcher", researcher)
    g.add_node("planner", planner)
    g.add_node("writer", writer)
    g.add_node("merge", merge)
    g.add_node("reviewer", reviewer)
    g.add_node("editor", editor)
    g.add_node("long_script_writer", long_script_writer)
    g.add_node("short_script_writer", short_script_writer)
    g.add_node("packager", packager)

    script_targets = ["long_script_writer", "short_script_writer", END]

    g.add_edge(START, "researcher")
    g.add_edge("researcher", "planner")
    g.add_conditional_edges("planner", fanout, ["writer"])
    g.add_edge("writer", "merge")
    g.add_edge("merge", "reviewer")
    g.add_conditional_edges("reviewer", route_after_review, ["editor", *script_targets])
    g.add_conditional_edges("editor", route_to_scripts, script_targets)
    g.add_node("director", director)
    g.add_node("cinematographer", cinematographer)
    g.add_node("producer", producer)

    g.add_conditional_edges("long_script_writer", route_after_scripts, ["director", END])
    g.add_conditional_edges("short_script_writer", route_after_scripts, ["director", END])
    g.add_edge("director", "cinematographer")
    g.add_edge("cinematographer", "producer")
    g.add_edge("producer", "packager")
    g.add_edge("packager", END)

    return g.compile().with_config({"max_concurrency": 2})

def build_script_graph():
    g = StateGraph(State)
    g.add_node("long_script_writer", long_script_writer)
    g.add_node("short_script_writer", short_script_writer)

    g.add_conditional_edges(
        START, route_to_scripts, ["long_script_writer", "short_script_writer", END]
    )
    g.add_edge("long_script_writer", END)
    g.add_edge("short_script_writer", END)
    return g.compile()

def build_production_graph():
    g = StateGraph(State)
    g.add_node("director", director)
    g.add_node("cinematographer", cinematographer)
    g.add_node("producer", producer)
    g.add_node("packager", packager)
    g.add_edge(START, "director")
    g.add_edge("director", "cinematographer")
    g.add_edge("cinematographer", "producer")
    g.add_edge("producer", "packager")
    g.add_edge("packager", END)
    return g.compile()


graph = build_graph()
script_graph = build_script_graph()
production_graph = build_production_graph()