from app.services.scriptcheck import check_script
from app.services.scriptsheet import build_sheet, validate_sheet
from types import SimpleNamespace as NS


LONG = "A close-up of a hand holding a glass bottle of red nail polish on a pastel table, soft side light, shallow depth of field"


def run():
    good = ("How does a computer learn to see? It starts out knowing nothing at all. A picture is just a grid of "
            "numbers, so the machine looks for patterns in them. First it finds simple edges, then shapes, then "
            "whole faces. But it has no idea what a face is. Each guess is checked against the right answer, and the errors nudge the settings. After "
            "millions of tries, the guesses become reliable. That is how a computer learns to see: pattern matching, "
            "practised until it feels like sight.")
    n = len(good.split())
    assert check_script(good, n) == [], check_script(good, n)
    bad = "So, welcome to this video! Let's dive into the revolutionary world. It is cool. It is cool. Follow for more."
    probs = check_script(bad, 100)
    assert len(probs) >= 4, probs
    survey = ("Why do some people argue that factories should belong to everyone? The answer is not just about "
              "nationalizing every industry. It depends on who controls production. Socialism defines that control as "
              "social ownership. Market socialism keeps prices. Democratic socialism adds workplace voting. "
              "Authoritarian socialism concentrates power in an elite. Social democracy mixes a market with "
              "redistribution. Thus socialism is any system where production is socially owned. Social ownership "
              "means the benefits are collectively held.")
    sp = check_script(survey, len(survey.split()))
    assert any("reads like a list" in p for p in sp) and any("no turn" in p for p in sp) \
        and any("never returns" in p for p in sp), sp
    hedgy = ("Why does socialism sound like everyone sharing everything? Yet the term hides many twists and debates. "
             "Many explanations may overlook some aspects of the core idea. Socialism replaces private owners with "
             "social ownership of production. Socialism is often understood as more than simple free sharing. A "
             "worker-owned bakery might distribute earnings among its staff. Others could keep markets for supplies. "
             "Socialism can reduce concentration of wealth. It is argued that this could lead to more jobs. Shared "
             "ownership may point toward a shared future.")
    hp = check_script(hedgy, len(hedgy.split()))
    assert any("hedge" in p for p in hp) and any("vague filler" in p for p in hp), hp
    data = {"video_title": "T", "visual_style": "dark", "format": "short", "aspect_ratio": "9:16", "total_sec": 5.0,
            "scenes": [{"number": 1, "start_sec": 0.0, "end_sec": 2.5, "duration_sec": 2.5, "narration": "Hello there."},
                       {"number": 2, "start_sec": 2.5, "end_sec": 5.0, "duration_sec": 2.5, "narration": "More."}]}
    sheet = build_sheet(data, {1: NS(role="hook", explains="x", ideal_visual="y", claim_ids=[0], source_ids=["S1"], image_prompt=LONG),
                         2: NS(role="conclusion", explains="x", ideal_visual="y", claim_ids=[], source_ids=[], image_prompt=LONG)},
                        {"script": {"tone": "t"}, "language": "en"}, "topic")
    assert validate_sheet(sheet) == [] and sheet["scenes"][0]["story_stage"] == "HOOK"
    data["scenes"][1]["start_sec"] = 3.0
    assert validate_sheet(build_sheet(data, {}, {"script": {}}, "t")), "a gap in time must be reported"
    print("script checks OK:", len(probs), "problems found in the bad script; sheet valid")


if __name__ == "__main__":
    run()