"""The video plan: legal forms, real-noun labels, footage cap, no repeated pictures, plan drives specs and backdrops.
No model request: the 'model' is a fake that returns a plan with deliberate mistakes in it."""
from types import SimpleNamespace as NS

from app.agents import video_planner as vp
from app.agents.video_planner import Moment, PartPlan, VideoPlan

TEXT = [
    "Why do people think socialism means government ownership?",
    "The word ownership sounds like state control,",
    "but the reality is broader.",
    "Socialism means the means of production, factories,",
    "tools, land are owned collectively, not privately.",
    "Imagine a bakery where bakers hold a share.",
    "Decisions are made together.",
    "The profit is split and the bread baked",
    "for community needs,",
    "not just market gain.",
]


def scenes():
    out = []
    for i, t in enumerate(TEXT, 1):
        part = 1 if i <= 3 else 2 if i <= 5 else 3
        out.append({"number": i, "title": f"Part {part}", "location": f"place {part}", "mood": "m", "narration": t,
                    "duration_sec": 2.4, "start_sec": (i - 1) * 2.4, "end_sec": i * 2.4})
    return out


def beats():
    b = {i: NS(role="explain_process", concrete=False, explains="x", visual="icon_row") for i in range(1, 11)}
    b[1] = NS(role="hook", concrete=True, explains="x", visual="footage")
    b[6] = NS(role="establish_place", concrete=True, explains="x", visual="footage")
    b[8] = NS(role="explain_process", concrete=True, explains="x", visual="footage")
    return b


def M(n, form, labels, icons, why="shows what the words say", q=""):
    return Moment(scene_number=n, point="p", form=form, labels=labels, icons=icons, footage_query=q, why=why)


def fake_plan():
    return VideoPlan(parts=[
        PartPlan(part=1, idea="Ownership is not the same as the state", moments=[
            M(1, "footage", ["government"], ["building"], q="government building"),
            M(2, "transfer", ["ownership", "state control"], ["lock", "building"]),
            M(3, "title", ["reality"], ["bulb"]),                       # a title card mid-video: not allowed
        ]),
        PartPlan(part=2, idea="Collective ownership", moments=[
            M(4, "steps", ["means of production", "factories", "collectively"], ["factory", "factory", "people"]),
            M(5, "versus", ["collectively", "privately"], ["people", "lock"]),
        ]),
        PartPlan(part=3, idea="A bakery makes it concrete", moments=[
            M(6, "footage", ["bakery"], ["bread"], q="bakers in bakery"),
            M(7, "badge", ["made together"], ["people"]),               # a fragment, not a noun
            M(8, "footage", ["profit"], ["coin"], q="fresh bread counter"),
            M(9, "badge", ["community needs"], ["house"], why=""),
            # piece 10 is not planned at all
        ]),
    ], missing_visuals=["a map of the countries named"])


class Fake:
    def with_structured_output(self, _):
        return self

    def invoke(self, _msgs):
        return fake_plan()


def run():
    data = {"scenes": scenes(), "aspect_ratio": "9:16"}
    by = beats()
    vp.get_llm = lambda: Fake()
    plan = vp.plan_video(data, by, "what is socialism?")
    moments, log = vp.finalize(plan, data, by, {"max_footage_share": 0.2})
    by_n = {m.scene_number: m for m in moments}
    assert len(moments) == 10 and [m.scene_number for m in moments] == list(range(1, 11)), "every piece exactly once"
    assert by_n[3].form == "badge", by_n[3]                              # title mid-video is refused
    assert by_n[1].form == "footage"                                     # the hook keeps its footage
    assert sum(m.form == "footage" for m in moments) <= 2, [m.form for m in moments]   # cap: 20% of 10
    assert all(m.form != "footage" or m.scene_number in (1, 6) for m in moments)      # strongest cases win
    assert "made together" not in by_n[7].labels and by_n[7].labels, by_n[7]          # fragment replaced by a noun
    assert by_n[4].icons[0] != by_n[4].icons[1], by_n[4].icons                        # no icon twice in one picture
    assert by_n[10].form in ("badge", "steps", "transfer") and by_n[10].labels, by_n[10]                      # unplanned piece still covered
    assert all(m.icons and len(m.icons) == len(m.labels) for m in moments if m.form != "data")
    assert all(i in vp.ICONS for m in moments for i in m.icons)
    assert any("no reason" in x for x in log) and any("title card" in x for x in log), log
    # the plan becomes the renderer's own specs
    sp = vp.moment_spec(by_n[5])
    assert sp["template"] == "icon_row" and sp["layout"] == "versus" and sp["icons"] == ["people", "lock"], sp
    assert vp.moment_spec(by_n[4])["layout"] == "arrow" and len(vp.moment_spec(by_n[4])["items"]) == 2   # 'collectively' is not said in piece 4: dropped, steps -> transfer
    assert vp.moment_spec(by_n[1])["template"] == "broll"
    # and it drives the footage search: only the parts with a footage piece, with the planner's own words
    from app.agents.footage import _fallback_queries, scene_groups
    chosen, bd = vp.backdrop_requests(moments, scene_groups(data), _fallback_queries)
    ids = [g["id"] for g in chosen]
    assert ids == [1, 3] or ids == [1], ids
    assert bd.scenes[0].queries[0] == "government building", bd.scenes[0]
    # a figure in the sentence is the only way into a data picture
    n = {"number": 1, "title": "t", "location": "l", "narration": "Costs rose 40 percent in 2020.", "duration_sec": 2}
    d2 = {"scenes": [n]}
    ok = vp.finalize(VideoPlan(parts=[PartPlan(part=1, idea="i", moments=[M(1, "data", [], [])])]), d2, {}, {})[0][0]
    assert ok.form == "data" and vp.moment_spec(ok) is None
    n["narration"] = "Costs rose a lot recently."
    bad = vp.finalize(VideoPlan(parts=[PartPlan(part=1, idea="i", moments=[M(1, "data", [], [])])]), d2, {}, {})[0][0]
    assert bad.form == "badge" and bad.labels, bad
    md = vp.render_markdown(plan, moments, data, log, "t")
    assert "Part 1" in md and "wanted" in md.lower() and "Repairs" in md
    print("plan OK: legal forms, noun labels, footage capped, titles refused, every piece covered, plan drives specs")


if __name__ == "__main__":
    run()