"""Which parts get footage, and the optional clip generator (with a fake video model: no network, no cost)."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

from app.agents.footage import choose_groups, scene_groups
from app.services import aigen


def beat(role, concrete, visual="diagram", vp="a slow shot of a factory floor"):
    return NS(role=role, concrete=concrete, visual=visual, tangent=False, camera_movement="slow push-in",
              video_prompt=vp, image_prompt="")


def data():
    sc = []
    for i, (title, loc) in enumerate([("A", "street"), ("A", "street"), ("B", "desk"), ("C", "plaza"), ("C", "plaza"),
                                      ("D", "lab")], 1):
        sc.append({"number": i, "title": title, "location": loc, "narration": f"n{i}", "start_sec": (i - 1) * 3.0,
                   "end_sec": i * 3.0, "clip": None, "bg": None})
    return {"aspect_ratio": "9:16", "scenes": sc}


def run():
    d = data()
    by = {1: beat("hook", True, "footage"), 2: beat("introduce_concept", False), 3: beat("explain_process", False),
          4: beat("emotional_impact", True), 5: beat("introduce_concept", False), 6: beat("show_statistic", False)}
    groups = scene_groups(d)
    chosen = choose_groups(groups, by, max_share=0.7, min_need=2)
    ids = [g["id"] for g in chosen]
    assert ids == [1, 3], ids       # the hook part and the emotional part; the explaining parts stay graphics

    # generator: off by default
    out = Path(tempfile.mkdtemp())
    assert aigen.generate_missing(d, by, {}, out / "g", out / "gen.json") is d and not any(s["bg"] for s in d["scenes"])

    calls = []

    def fake(prompt, path, portrait, model, resolution):
        calls.append(prompt)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"0" * 50_000)
    real = aigen.make_clip
    aigen.make_clip = fake
    try:
        by2 = {i: beat("introduce_concept", False) for i in range(1, 7)}
        for n in (1, 4, 6):
            by2[n] = beat("hook" if n == 1 else "emotional_impact", True, "footage")
        cfg = {"enabled": True, "max_clips": 2}
        aigen.generate_missing(d, by2, cfg, out / "g", out / "gen.json")
        got = [s["number"] for s in d["scenes"] if s["bg"]]
        assert len(got) == 2 and len(calls) == 2, (got, calls)          # capped at max_clips
        assert all(d["scenes"][n - 1]["bg"]["generated"] for n in got)
        assert "No text" in calls[0] and "slow push-in" in calls[0]
        # a second run reuses the saved files: no new model call
        d2 = data()
        aigen.generate_missing(d2, by2, cfg, out / "g", out / "gen.json")
        assert len(calls) == 2 and sum(1 for s in d2["scenes"] if s["bg"]) == 2

        # a failure is logged once, not retried, and a quota error stops the loop
        def boom(prompt, path, portrait, model, resolution):
            calls.append("boom")
            raise RuntimeError("429 RESOURCE_EXHAUSTED quota")
        aigen.make_clip = boom
        d3 = data()
        out3 = Path(tempfile.mkdtemp())
        aigen.generate_missing(d3, by2, {"enabled": True, "max_clips": 3}, out3 / "g", out3 / "gen.json")
        assert calls.count("boom") == 1 and not any(s["bg"] for s in d3["scenes"])
        log = json.loads((out3 / "gen.json").read_text())
        assert any("error" in v for v in log.values())
        aigen.generate_missing(d3, by2, {"enabled": True, "max_clips": 3}, out3 / "g", out3 / "gen.json")
        assert calls.count("boom") == 1      # the failed scene is not tried again
    finally:
        aigen.make_clip = real
    print("gen OK: footage only for needed parts; generator is capped, cached and fails safe")


if __name__ == "__main__":
    run()