"""Need-based footage, looks, camera moves and the quality gate, on a made-up 10-scene plan."""
import os
import tempfile
from types import SimpleNamespace as NS

from app.services.flow import assign_looks, footage_need, quality_gate

CLIP = os.path.join(tempfile.mkdtemp(), "x.mp4")
open(CLIP, "wb").write(b"0" * 5000)


def spec(tpl, **kw):
    base = dict(template=tpl, headline="", subline="", icon="none", layout="none", items=[], items2=[], bullets=[],
                labels=[], values=[], cues=[], cues2=[])
    return {"graphic": {"spec": {**base, **kw}}}


def scenes():
    out = []
    for i in range(1, 11):
        s = {"number": i, "title": "t", "narration": f"narration number {i} about factories", "duration_sec": 2.4,
             "start_sec": (i - 1) * 2.4, "end_sec": i * 2.4, "bg": {"file": CLIP, "start": 0, "dim": 0.5}}
        if i % 3 == 0:
            s.update(spec("title_card", headline="Big idea"))
        elif i % 2 == 0:
            s.update(spec("diagram", layout="flow", items=["a b", "c d"], icon="gear"))
        else:
            s.update(spec("diagram", layout="fan_in", items=["a", "b", "c"], items2=["d"]))
        out.append(s)
    return out


def beat(role="introduce_concept", concrete=False, visual="diagram", tangent=False):
    return NS(role=role, concrete=concrete, visual=visual, tangent=tangent, camera_movement="")


def beats():
    b = {i: beat() for i in range(1, 11)}
    b[1] = beat("hook", True, "footage")                 # needs a camera
    b[3] = beat("establish_place", True)                 # needs a camera, and its graphic is only a title
    b[6] = beat("emotional_impact", True)                # same
    b[9] = beat("conclusion", True)                      # a little, but it is a title card: footage helps
    b[4] = beat("explain_process", False)                # drawn graphic is better
    return b


def run():
    assert footage_need(beat("hook", True, "footage")) >= 3 and footage_need(beat("explain_process")) < 1
    data = {"scenes": scenes()}
    looks = assign_looks(data, beats())
    withbg = [s["number"] for s in data["scenes"] if s["bg"]]
    assert 1 in withbg and 3 in withbg, withbg
    assert all(n in (1, 3, 6, 9, 1, 5, 7, 10, 2, 4, 8) for n in withbg) and len(withbg) <= 4, withbg   # cap: 40% of 10
    for s in data["scenes"]:                                   # no footage where nothing needs it
        if s["number"] in (2, 4, 8):
            assert s["bg"] is None and s["look"] == "graphic", s["number"]
    assert all(not (looks[i] == looks[i + 1] == "broll") for i in range(len(looks) - 1)), looks
    # a bare title card with no footage is not left as a text card
    t9 = [s for s in data["scenes"] if s["number"] == 9][0]
    assert t9["graphic"]["spec"]["template"] in ("icon_row", "broll"), t9["graphic"]["spec"]["template"]
    assert {s["cam"] for s in data["scenes"]} >= {"push_in", "pan_left", "pull_out"}
    card = quality_gate(data, {})
    assert card["scenes"] == 10 and card["score"] >= 80, card
    assert 0 < card["footage_share"] <= 0.5, card
    # a missing clip file is reported, not counted as footage
    first = [s for s in data["scenes"] if s["bg"]][0]
    saved = first["bg"]["file"]
    first["bg"]["file"] = "nope/missing.mp4"
    lost = quality_gate(data, {})
    assert any("missing" in x for x in lost["issues"]), lost
    first["bg"]["file"] = saved
    # footage on every scene is too much
    many = {"scenes": scenes()}
    for s in many["scenes"]:
        s["look"] = "overlay"
    over = quality_gate(many, {})
    assert any("limit" in x for x in over["issues"]), over
    # labels: dashes made plain, a light verb dropped, steps follow the sentence
    t = {"number": 1, "title": "Non\u2011Market", "narration": "Imagine a bakery where bakers hold a share.",
         "duration_sec": 2.4, **spec("icon_row", layout="arrow", items=["bakers hold share", "imagine", "bakery"])}
    assign_looks({"scenes": [t]})
    assert t["title"] == "Non-Market" and t["graphic"]["spec"]["items"][0] == "bakery", t["graphic"]["spec"]["items"]
    assert "imagine" not in t["graphic"]["spec"]["items"]
    # no footage anywhere, long scenes: the gate must complain on pace
    for s in data["scenes"]:
        s["bg"], s["look"], s["duration_sec"] = None, "graphic", 5.0
    bad = quality_gate(data, {})
    assert not bad["passed"] and any("pace" in x for x in bad["issues"]), bad
    # a scene without any picture is repaired
    data["scenes"][0].pop("graphic")
    card = quality_gate(data, {})
    assert data["scenes"][0]["graphic"]["spec"]["template"] == "title_card" and card["fixed"]
    print("flow OK: footage only where needed, capped, looks mixed, gate scores and repairs")


if __name__ == "__main__":
    run()