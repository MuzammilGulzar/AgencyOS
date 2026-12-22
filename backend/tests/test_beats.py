"""No model calls. Checks the visual rules and the claim-repair policy.
Run from backend/:  python -m tests.test_beats
"""
from app.agents.verifier import is_bad
from app.graph.video_models import Beat
from app.motion.registry import enforce, text_share


def beat(n, visual, fallback="title_card", concrete=False, claims=()):
    return Beat(scene_number=n, role="explain_process", explains="x", claim_ids=list(claims),
                source_ids=[], concrete=concrete, tangent=False, ideal_visual="x",
                visual=visual, fallback=fallback)


def merge_test():
    from app.agents.pacing import merge_short_beats
    from app.graph.video_models import Scene, Storyboard
    words = {1: "A crowd can outguess one expert when many guesses combine.", 2: "That is overfitting.",
             3: "Random forests fix this by growing many different trees together.", 4: "Why?",
             5: "Because averaging cancels the noise each single tree memorizes."}
    sc = [Scene(number=n, title=f"t{n}", narration=t, location="l", visual_concept="v", mood="m",
                on_screen_text="", music_sfx="", transition="cut") for n, t in words.items()]
    out = merge_short_beats(Storyboard(video_title="x", visual_style="y", scenes=sc), 7)
    assert [s.number for s in out.scenes] == list(range(1, len(out.scenes) + 1))
    assert all(len(s.narration.split()) >= 7 for s in out.scenes), [s.narration for s in out.scenes]
    assert " ".join(s.narration for s in out.scenes) == " ".join(words.values()), "narration changed"
    again = merge_short_beats(out, 7)
    assert [s.narration for s in again.scenes] == [s.narration for s in out.scenes], "not idempotent"
    print(f"beat merge OK: {len(sc)} scenes -> {len(out.scenes)}")


def data_test():
    import re
    import sys
    import types
    if "app.services.factcheck" not in sys.modules or sys.modules["app.services.factcheck"].all_values(" 5 ") is None:
        fc = types.ModuleType("app.services.factcheck")  # small stand-in for the real helpers
        fc.all_values = lambda text: {float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", text)}
        fc.in_values = lambda v, allowed: float(v) in allowed
        fc.significant = lambda text: [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", text)]
        sys.modules["app.services.factcheck"] = fc
    from app.services.datacheck import check_data_spec
    ctx = "It began in 1943 and the perceptron followed in 1958. Today 62 percent agree."
    spec = dict(template="timeline", headline="", labels=["Neuron", "Perceptron", "Invented thing"],
                values=[1958, 1943, 1999], suffix="")
    out, issues = check_data_spec(dict(spec), ctx, "T")
    assert out["template"] == "timeline" and out["values"] == [1943, 1958], out  # unsupported year dropped, sorted
    bad = dict(template="donut", headline="", labels=["A", "B"], values=[62, 30], suffix="%")
    out, issues = check_data_spec(dict(bad), ctx, "Votes")
    assert out["template"] == "title_card" and out["headline"] == "Votes", out  # 30 is not in the narration
    ok = dict(template="donut", headline="", labels=["A"], values=[62], suffix="%")
    assert check_data_spec(dict(ok), ctx, "x")[0]["template"] == "title_card"  # needs 2 slices
    print("data guard OK")


def run():
    data_test()
    merge_test()
    scenes = [
        {"number": 1, "narration": "Can a crowd of computers beat one?"},
        {"number": 2, "narration": "Bagging samples with replacement."},
        {"number": 3, "narration": "Bagging samples again."},
        {"number": 4, "narration": "They registered it in 2006."},
        {"number": 5, "narration": "Accuracy rose from 80 to 95 percent."},
        {"number": 6, "narration": "Thanks for watching."},
    ]
    claims = [{"source_ids": ["S1", "S4"]}, {"source_ids": ["S1"]}]
    beats = [beat(1, "footage", concrete=True, claims=[0]),
             beat(2, "footage", "bullet_reveal", concrete=False, claims=[0, 1]),   # abstract: no footage
             beat(3, "bullet_reveal", "title_card"),                                  # repeats scene 2
             beat(4, "big_number", "title_card"),
             beat(5, "bar_chart", "bullet_reveal"),                                   # needs 2 figures: ok
             beat(6, "cta_card", "title_card")]
    out, log = enforce(beats, scenes, claims)
    v = [b.visual for b in out]
    assert v[0] == "footage"
    assert v[1] != "footage", v
    assert all(v[i] != v[i - 1] for i in range(1, len(v))), v
    assert v[3] == "big_number" and v[5] == "cta_card"
    assert out[1].source_ids == ["S1", "S4"]
    enforce(out, scenes, claims)  # idempotent
    # a cta that is not last, and a big_number without any figure, are both refused
    out2, _ = enforce([beat(1, "cta_card", "title_card"), beat(2, "big_number", "bullet_reveal"),
                       beat(3, "title_card")], scenes[:3], claims)
    assert out2[0].visual != "cta_card" and out2[1].visual != "big_number", [b.visual for b in out2]
    d1, _ = enforce([beat(1, "diagram", "title_card"), beat(2, "diagram", "title_card")], scenes[:2], claims)
    assert [b.visual for b in d1] == ["diagram", "diagram"], "diagrams may follow each other"
    print("visual rules OK:", v, "| text cards %d/%d" % text_share(out))
    for line in log:
        print("  rule:", line)

    # the "far better performance" case must now be repaired
    far = {"kind": "comparison", "status": "partly_supported", "text": "far better performance", "note": ""}
    assert is_bad(far)
    assert not is_bad({"kind": "analogy", "status": "partly_supported", "text": "", "note": ""})
    assert not is_bad({"kind": "definition", "status": "supported", "text": "", "note": ""})
    assert not is_bad({"kind": "mechanism", "status": "common_knowledge", "text": "", "note": ""})
    assert is_bad({"kind": "date", "status": "partly_supported", "text": "", "note": ""})
    print("claim repair policy OK")


if __name__ == "__main__":
    run()