from ..graph.state import State
from ..graph.video_models import ASPECT_RATIO, WORDS_PER_SECOND


def duration_of(narration: str) -> int:
    # return max(3, round(len(narration.split()) / WORDS_PER_SECOND))
    return max(2, round(len(narration.split()) / WORDS_PER_SECOND))


def mmss(t: float) -> str:
    m, s = divmod(int(t), 60)
    return f"{m:02d}:{s:02d}"


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build(kind: str, board, shot_list) -> dict:
    shots = {s.scene_number: s.shots for s in shot_list.scenes}
    clock, scenes = 0, []
    for sc in board.scenes:
        dur = duration_of(sc.narration)
        scenes.append(
            {
                **sc.model_dump(),
                "start_sec": clock,
                "end_sec": clock + dur,
                "duration_sec": dur,
                "shots": [s.model_dump() for s in shots.get(sc.number, [])],
            }
        )
        clock += dur
    return {
        "video_title": board.video_title,
        "format": kind,
        "aspect_ratio": ASPECT_RATIO[kind],
        "visual_style": board.visual_style,
        "total_sec": clock,
        "scenes": scenes,
    }


def render_markdown(d: dict) -> str:
    out = [
        f"# {d['video_title']}",
        f"**Format:** {d['format']} ({d['aspect_ratio']})  ",
        f"**Total length:** {mmss(d['total_sec'])}  ",
        f"**Visual style:** {d['visual_style']}",
        "",
    ]
    for s in d["scenes"]:
        out += [
            f"## Scene {s['number']}: {s['title']}  [{mmss(s['start_sec'])} - {mmss(s['end_sec'])}]",
            f"- **Location:** {s['location']}",
            f"- **Visual:** {s['visual_concept']}",
            f"- **Mood:** {s['mood']}",
            f"- **Narration:** {s['narration']}",
        ]
        if s["on_screen_text"]:
            out.append(f"- **On-screen text:** {s['on_screen_text']}")
        out += [f"- **Music/SFX:** {s['music_sfx']}", f"- **Transition:** {s['transition']}", ""]
        for i, sh in enumerate(s["shots"], 1):
            out += [
                f"**Shot {i}:** {sh['shot_type']}, {sh['camera_angle']}, {sh['camera_movement']}, "
                f"{sh['lens']}",
                f"- Lighting: {sh['lighting']} | Palette: {sh['color_palette']}",
                f"- Composition: {sh['composition']}",
                f"- Image prompt: {sh['image_prompt']}",
                "",
            ]
    return "\n".join(out)


def render_srt(d: dict) -> str:
    cues = []
    for i, s in enumerate(d["scenes"], 1):
        cues.append(
            f"{i}\n{srt_time(s['start_sec'])} --> {srt_time(s['end_sec'])}\n{s['narration']}\n"
        )
    return "\n".join(cues)


def producer(state: State) -> dict:
    productions = {}
    for kind, board in state.get("storyboards", {}).items():
        data = build(kind, board, state["shot_lists"][kind])
        productions[kind] = {
            "data": data,
            "markdown": render_markdown(data),
            "srt": render_srt(data),
        }
    return {"productions": productions}