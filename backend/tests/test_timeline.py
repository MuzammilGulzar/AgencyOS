"""Timeline form: marks are words said aloud, built up across pieces, cued to the voice, drawn by the existing template."""
from types import SimpleNamespace as NS

from app.agents import video_planner as vp
from app.agents.video_planner import Moment, PartPlan, VideoPlan
from app.services.cues import labels_for

TEXT = ["Working memory lasts seconds, not minutes.",
        "A few hours later the connections stabilise.",
        "Over years the memory spreads across the cortex.",
        "Nothing else happens."]


def scenes():
    return [{"number": i, "title": "Time", "location": "t", "mood": "m", "narration": t, "duration_sec": 2.5,
             "start_sec": (i - 1) * 2.5, "end_sec": i * 2.5} for i, t in enumerate(TEXT, 1)]


def M(n, form, labels, roles=(), build=False, icons=()):
    return Moment(scene_number=n, point="p", form=form, labels=list(labels), icons=list(icons), roles=list(roles),
                  builds_on_previous=build, why="time grows from seconds to years")


def run():
    data = {"scenes": scenes(), "aspect_ratio": "9:16", "total_sec": 10.0}
    by = {i: NS(role="show_timeline", concrete=False, explains="x", visual="timeline") for i in range(1, 5)}
    plan = VideoPlan(parts=[PartPlan(part=1, idea="time scales", moments=[
        M(1, "timeline", ["seconds", "minutes"], ["working memory", "fades"]),
        M(2, "timeline", ["hours"], ["connections stabilise"], build=True),
        M(3, "timeline", ["years", "decades"], ["memory spreads", "invented"], build=True),
        M(4, "timeline", ["moment"], ["nothing"]),                      # one mark, no build: a badge
    ])])
    mo, log = vp.finalize(plan, data, by, {})
    b = {m.scene_number: m for m in mo}
    assert b[1].form == "timeline" and b[1].labels == ["seconds", "minutes"], b[1]
    assert b[1].roles[1] == "", b[1].roles      # event words are checked against the text
    assert b[3].labels[-1] != "decades", b[3].labels                              # a mark the narrator never says is dropped
    assert "years" in b[3].labels, b[3]
    assert b[4].form == "badge", b[4]
    sp = vp.moment_spec(b[1])
    assert sp["template"] == "timeline" and sp["items2"] == ["seconds", "minutes"] and sp["values"] == [0.0, 1.0], sp
    assert labels_for(sp)[0] == ["seconds", "minutes"], labels_for(sp)
    # draw it
    from PIL import Image
    from app.motion import render
    print("timeline plan OK:", [(m.scene_number, m.form, m.labels, m.carry) for m in mo])


if __name__ == "__main__":
    run()