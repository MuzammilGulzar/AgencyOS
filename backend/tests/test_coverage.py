"""A model that runs out of room silently skips the last scenes. The planners must notice and fill the gap."""
import os
os.environ.setdefault("MODEL_NAME", "test")
from types import SimpleNamespace as NS

from app.agents import beat_planner as bp
from app.agents import motion_designer as md
from app.graph.video_models import Beat, BeatPlan, MotionPlan, MotionSpec


def beat(n):
    return Beat(scene_number=n, role="present_evidence", explains="x", claim_ids=[], source_ids=[], concrete=False,
                tangent=False, ideal_visual="y", visual="diagram", fallback="title_card")


def spec(n):
    return MotionSpec(scene_number=n, template="diagram", headline="", subline="", number_start=0, number_end=0,
                      prefix="", suffix="", bullets=[], labels=[], values=[], layout="flow", items=["a", "b"],
                      items2=[], icon="none")


class Fake:
    """Answers the first request for only the first half of the scenes (as a truncated model does)."""
    def __init__(self, make, plan, field, fail_second=False):
        self.make, self.plan, self.field, self.calls, self.fail_second = make, plan, field, 0, fail_second

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        import re
        nums = [int(m) for m in re.findall(r"Scene (\d+)", messages[-1].content)]
        self.calls += 1
        if self.calls == 2 and self.fail_second:
            raise RuntimeError("model down")
        if self.calls == 1:
            nums = nums[: len(nums) // 2]
        return self.plan(**{self.field: [self.make(n) for n in nums]})


def scenes(k):
    return [{"number": i, "title": "t", "narration": f"scene number {i} narration here", "duration_sec": 3,
             "on_screen_text": "", "visual_concept": "v"} for i in range(1, k + 1)]


class Full(Fake):
    def invoke(self, messages):
        import re
        nums = [int(m) for m in re.findall(r"Scene (\d+)", messages[-1].content)]
        self.calls += 1
        return self.plan(**{self.field: [self.make(n) for n in nums]})


def run():
    bp.CHUNK = md.CHUNK = 100
    data = {"video_title": "T", "scenes": scenes(10)}
    f = Fake(beat, BeatPlan, "beats")
    bp.get_llm = lambda: f
    plan = bp.plan_beats(data, [])
    assert [b.scene_number for b in plan.beats] == list(range(1, 11)) and f.calls == 2, (f.calls, plan)
    f = Fake(beat, BeatPlan, "beats", fail_second=True)
    bp.get_llm = lambda: f
    plan = bp.plan_beats(data, [])
    assert [b.scene_number for b in plan.beats] == list(range(1, 11))
    f = Fake(spec, MotionPlan, "scenes", fail_second=True)
    md.get_llm = lambda: f
    out = md.design_graphics(scenes(8), None)
    assert [m.scene_number for m in out.scenes] == list(range(1, 9)), out
    bp.CHUNK = md.CHUNK = 4   # long videos are planned in small requests
    f = Full(beat, BeatPlan, "beats")
    bp.get_llm = lambda: f
    plan = bp.plan_beats(data, [])
    assert [b.scene_number for b in plan.beats] == list(range(1, 11)) and f.calls == 3, f.calls
    f = Full(spec, MotionPlan, "scenes")
    md.get_llm = lambda: f
    assert len(md.design_graphics(scenes(10), None).scenes) == 10 and f.calls == 3
    print("coverage OK: skipped scenes are re-asked, and a plain beat or graphic fills any gap")


if __name__ == "__main__":
    run()