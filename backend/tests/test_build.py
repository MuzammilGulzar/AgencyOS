"""Chat, panel and checklist pictures, build-up across a part, the render gate and the post-render check. No model request."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

from app.agents import video_planner as vp
from app.agents.video_planner import Moment, PartPlan, VideoPlan
from app.services import qc

TEXT = [
    "A customer asks: where is my parcel?",
    "The bot answers: it was delivered yesterday.",
    "But the parcel never arrived.",
    "That wrong answer is called a hallucination.",
    "So the system needs three checks: identity, access and logging.",
    "Identity says who is asking.",
]


def scenes():
    out = []
    for i, t in enumerate(TEXT, 1):
        part = 1 if i <= 3 else 2
        out.append({"number": i, "title": f"Part {part}", "location": f"p{part}", "mood": "m", "narration": t,
                    "duration_sec": 2.4, "start_sec": (i - 1) * 2.4, "end_sec": i * 2.4})
    return out


def M(n, form, labels, icons=(), roles=(), build=False):
    return Moment(scene_number=n, point="p", form=form, labels=list(labels), icons=list(icons), roles=list(roles),
                  builds_on_previous=build, why="shows the exchange as it happens")


def run():
    data = {"scenes": scenes(), "aspect_ratio": "9:16", "total_sec": 14.4}
    by = {i: NS(role="explain_process", concrete=False, explains="x", visual="diagram") for i in range(1, 7)}
    plan = VideoPlan(parts=[
        PartPlan(part=1, idea="a wrong answer", moments=[
            M(1, "chat", ["where is my parcel?"], roles=["ask"]),
            M(2, "chat", ["it was delivered yesterday"], roles=["wrong"], build=True),
            M(3, "badge", ["parcel"], ["cart"], build=True),                      # different family: starts fresh
        ]),
        PartPlan(part=2, idea="checks", moments=[
            M(4, "badge", ["hallucination"], ["bulb"]),
            M(5, "checklist", ["identity", "access", "logging", "something invented"], roles=["yes", "yes", "yes", "yes"]),
            M(6, "checklist", ["identity says who is asking"], roles=["yes"], build=True),
        ])])
    mo, log = vp.finalize(plan, data, by, {})
    b = {m.scene_number: m for m in mo}
    assert b[2].carry == 1 and b[2].labels == ["where is my parcel?", "it was delivered yesterday"], b[2]
    assert b[2].roles == ["ask", "wrong"], b[2].roles
    assert b[3].carry == 0 and not b[3].builds_on_previous, b[3]
    assert b[5].labels == ["identity", "access", "logging"], b[5].labels         # the invented row is dropped
    assert b[6].carry == 3 and len(b[6].labels) == 4, b[6]                      # the checklist keeps its 3 rows and gains one
    sp = vp.moment_spec(b[2])
    assert sp["template"] == "chat" and sp["carry"] == 1 and sp["icons"] == ["ask", "wrong"], sp
    # a built-up flow of four becomes a diagram with its icons
    long_ = [M(i, "steps" if i > 1 else "badge", [w], [ic], build=i > 1)
             for i, (w, ic) in enumerate([("parcel", "cart"), ("bot", "gear"), ("answers", "bulb"), ("yesterday", "clock")], 1)]
    d2 = {"scenes": [{"number": i, "title": "T", "location": "l", "narration": f"the {w} here", "duration_sec": 2,
                      "start_sec": (i - 1) * 2, "end_sec": i * 2} for i, (w, _) in enumerate(
                          [("parcel", 0), ("bot", 0), ("answers", 0), ("yesterday", 0)], 1)], "total_sec": 8}
    mo2, _ = vp.finalize(VideoPlan(parts=[PartPlan(part=1, idea="i", moments=long_)]), d2, {}, {})
    assert mo2[3].carry == 3 and len(mo2[3].labels) == 4 and vp.moment_spec(mo2[3])["template"] == "diagram", mo2[3]
    assert "builds on" in vp.render_markdown(plan, mo, data, log, "t")

    # review rules: repeated footage, long single holds, abstract labels, one-row checklists, build across a part change
    d3 = {"scenes": [{"number": i, "title": "A" if i < 3 else "B", "location": "l", "narration": t, "duration_sec": d,
                      "start_sec": 0, "end_sec": 1} for i, (t, d) in enumerate([
        ("Your phone trains it.", 2.0), ("The phone sends updates.", 2.0), ("The server averages them.", 5.0),
        ("Protecting data is an important focus.", 2.0), ("It needs one check: identity.", 2.0),
        ("Your phone again.", 2.0), ("Phone once more.", 2.0)], 1)], "total_sec": 17}
    by3 = {i: NS(role="hook" if i == 1 else "explain_process", concrete=True, explains="x", visual="footage") for i in range(1, 8)}
    pl = VideoPlan(parts=[PartPlan(part=1, idea="i", moments=[
        M(1, "footage", ["phone"], ["phone"]), M(2, "badge", ["phone"], ["phone"]),
        M(3, "badge", ["server"], ["server"], build=True), M(4, "together", ["data", "focus"], ["eye", "shield"]),
        M(5, "checklist", ["identity"], roles=["yes"]), M(6, "footage", ["phone"], ["phone"]),
        M(7, "footage", ["phone"], ["phone"])])])
    for i in (1, 6, 7):
        pl.parts[0].moments[i - 1 if i == 1 else (5 if i == 6 else 6)].footage_query = "person with phone"
    mo3, lg3 = vp.finalize(pl, d3, by3, {"max_footage_share": 0.9})
    c = {m.scene_number: m for m in mo3}
    assert c[6].form == "badge" and any("already filmed" in x for x in lg3), [(m.scene_number, m.form) for m in mo3]
    assert any("holds ONE picture for 5.0s" in x for x in lg3), lg3
    assert "focus" not in c[4].labels, c[4]
    assert c[5].form in ("badge", "steps", "transfer") and "checklist" != c[5].form, c[5]
    assert c[3].carry == 1 and c[3].labels == ["phone", "server"], c[3]        # built on the piece before, across the part change
    from app.motion.icons import draw_icon, pick_icon
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (400, 100)); dd = ImageDraw.Draw(img)
    for k, n in enumerate(("phone", "server", "cloud", "battery", "wifi", "key", "eye")):
        assert draw_icon(dd, n, 30 + k * 55, 50, 22, (255, 255, 255), (255, 200, 0), (0, 0, 0)), n
    assert pick_icon("smartphone") == "phone" and pick_icon("battery power") == "battery" and pick_icon("central server") == "server"

    # the render gate
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        ok = {"total_sec": 4.8, "scenes": [
            {"number": 1, "start_sec": 0, "end_sec": 2.4, "graphic": {"spec": {"template": "chat"}}, "bg": {"file": str(td / "nope.mp4")}, "look": "overlay"},
            {"number": 2, "start_sec": 2.4, "end_sec": 4.8, "graphic": {"spec": {"template": "panel"}}}]}
        rep = qc.verify_coverage(ok, td / "coverage.json")
        assert rep["ok"] and ok["scenes"][0]["bg"] is None and ok["scenes"][0]["look"] == "graphic" and rep["repaired"], rep
        assert qc.coverage_is_current(td / "coverage.json", ok)
        ok["scenes"][1]["graphic"]["spec"]["items"] = ["changed"]
        assert not qc.coverage_is_current(td / "coverage.json", ok), "a changed timeline invalidates the report"
        bad = {"total_sec": 9.0, "scenes": [
            {"number": 1, "start_sec": 0, "end_sec": 2, "graphic": {"spec": {"template": "chat"}}},
            {"number": 2, "start_sec": 4, "end_sec": 6, "graphic": {"spec": {"template": "nonsense"}}}]}
        try:
            qc.verify_coverage(bad)
            raise AssertionError("a gap must block the render")
        except SystemExit as e:
            msg = str(e)
            assert "gap of 2.0s before scene 2" in msg and "unknown picture type" in msg and "ends at 6.0s" in msg, msg
    print("build OK: chat/panel/checklist specs, build-up with carry, render gate blocks gaps and repairs missing clips")


if __name__ == "__main__":
    run()