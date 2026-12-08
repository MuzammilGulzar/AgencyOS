# import json
# import re
# import time
# from pathlib import Path

# from ..agents.assembler import assemble, credits
# from ..agents.director import direct
# from ..agents.footage import fetch_footage
# from ..agents.motion_designer import design_graphics
# from ..agents.packager import package, render_markdown
# from ..agents.producer import build
# from ..agents.scout import plan_footage
# from ..agents.style_script import write_script
# from ..agents.voiceover import narrate
# from ..graph.builder import researcher
# from ..graph.video_models import MotionPlan, ScoutPlan, ShotList, Storyboard
# from ..services import tts
# from ..services.align import caption_words
# from ..services.captions import build_ass
# from ..styles import load_style

# TRANSIENT = ("503", "504", "429", "UNAVAILABLE", "DEADLINE", "RESOURCE_EXHAUSTED",
#              "timed out", "timeout", "disconnected", "overloaded")


# def attempt(label: str, fn, *args, tries: int = 4):
#     """Call fn, retrying only when the error looks like a temporary server problem."""
#     for i in range(1, tries + 1):
#         try:
#             return fn(*args)
#         except Exception as e:
#             if i == tries or not any(m.lower() in str(e).lower() for m in TRANSIENT):
#                 raise
#             wait = 15 * i
#             print(f"          {label} hit a temporary error, retry {i}/{tries - 1} in {wait}s", flush=True)
#             time.sleep(wait)


# def make_short(topic: str, style_name: str | None = None, preview: bool = True) -> Path:
#     style = load_style(style_name)
#     slug = re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:50] or "short"
#     run = Path("production/runs") / slug
#     run.mkdir(parents=True, exist_ok=True)
#     t0 = time.time()

#     def step(msg: str) -> None:
#         print(f"[{time.time() - t0:5.0f}s] {msg}", flush=True)

#     step("researching")
#     research_file = run / "research.md"
#     if research_file.exists():
#         research = research_file.read_text(encoding="utf-8")
#         print("          (reusing saved research)")
#     else:
#         research = attempt("research", researcher, {"topic": topic}).get("research", "")
#         research_file.write_text(research, encoding="utf-8")

#     step("writing script")
#     script_file = run / "script.txt"
#     if script_file.exists():
#         script = script_file.read_text(encoding="utf-8")
#         print("          (reusing saved script)")
#     else:
#         script = attempt("script", write_script, topic, research, style)
#         script_file.write_text(script, encoding="utf-8")
#     print(f"          {len(script.split())} words (target {style['script']['words_target']})")

#     step("directing")
#     board_file = run / "storyboard.json"
#     if board_file.exists():
#         board = Storyboard.model_validate_json(board_file.read_text(encoding="utf-8"))
#         print("          (reusing saved storyboard)")
#     else:
#         board = attempt("director", direct, topic, "short", script, style["pacing"])
#         board_file.write_text(board.model_dump_json(indent=2), encoding="utf-8")
#     data = build("short", board, ShotList(scenes=[]))
#     print(f"          {len(data['scenes'])} scenes")

#     step("voiceover and timing")
#     gap = style["voice"]["pause_between_sentences_sec"]
#     tag = "|".join(str(x) for x in (tts.ENGINE, getattr(tts, "KOKORO_VOICE", ""),
#                                     getattr(tts, "KOKORO_SPEED", ""), tts.PIPER_VOICE, gap))
#     timed_file = run / "timed.json"
#     saved = json.loads(timed_file.read_text(encoding="utf-8")) if timed_file.exists() else None
#     if saved and saved.get("tts_tag") == tag and Path(saved["audio_file"]).exists():
#         data = saved
#         print("          (reusing saved voiceover)")
#     else:
#         data = narrate(data, run / "audio", gap=gap)
#         data["tts_tag"] = tag
#         timed_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
#     print(f"          {data['total_sec']}s total")

#     step("finding stock footage")
#     scout_file = run / "scout.json"
#     if scout_file.exists():
#         plan = ScoutPlan.model_validate_json(scout_file.read_text(encoding="utf-8"))
#         print("          (reusing saved footage plan)")
#     else:
#         plan = attempt("scout", plan_footage, data)
#         scout_file.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
#     data = fetch_footage(data, plan, run / "clips")

#     needs = [s for s in data["scenes"] if not s.get("clip")]
#     if needs:
#         step(f"designing graphics for {len(needs)} scenes")
#         graphics_file = run / "graphics.json"
#         if graphics_file.exists():
#             gplan = MotionPlan.model_validate_json(graphics_file.read_text(encoding="utf-8"))
#             print("          (reusing saved graphics designs)")
#         else:
#             gplan = attempt("graphics", design_graphics, needs)
#             graphics_file.write_text(gplan.model_dump_json(indent=2), encoding="utf-8")
#         specs = {m.scene_number: m.model_dump() for m in gplan.scenes}
#         for s in needs:
#             if s["number"] in specs:
#                 s["graphic"] = {"spec": specs[s["number"]]}

#     step("captions")
#     words = json.loads((run / "audio" / "words.json").read_text(encoding="utf-8"))
#     caps = caption_words(data["scenes"], words, data["narration_sec"])
#     ass = run / "captions.ass"
#     ass.write_text(build_ass(caps, data["aspect_ratio"], style["caption_style"]), encoding="utf-8")

#     step("assembling " + ("preview" if preview else "full size"))
#     video = assemble(data, run / "video" / ("preview.mp4" if preview else "final.mp4"),
#                      ass, style["caption_style"], preview, True, style)

#     step("packaging")
#     pack_file = run / "packaging.md"
#     if not pack_file.exists():
#         md = render_markdown(attempt("packaging", package, topic, "short", script), "short")
#         md += "\n\n## Credits\n" + "\n".join(credits(data) or ["(no stock clips used)"])
#         pack_file.write_text(md, encoding="utf-8")
#     (run / "scenes.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

#     step(f"DONE -> {video}")
#     return video


import json
import re
import time
from collections import Counter
from pathlib import Path

from ..agents.assembler import assemble, credits
from ..agents.director import direct
from ..agents.fact_research import ResearchError, build_research, sources_markdown
from ..agents.footage import fetch_footage
from ..agents.motion_designer import design_graphics
from ..agents.packager import package, render_markdown
from ..agents.producer import build
from ..agents.scout import plan_footage
from ..agents.style_script import write_script
from ..agents.verifier import fact_check_markdown, verify_script
from ..agents.voiceover import narrate
from ..graph.video_models import MotionPlan, ScoutPlan, ShotList, Storyboard
from ..services import tts
from ..services.align import caption_words
from ..services.captions import build_ass
from ..services.factcheck import sanitize_spec
from ..styles import load_style

TRANSIENT = ("503", "504", "429", "UNAVAILABLE", "DEADLINE", "RESOURCE_EXHAUSTED",
             "timed out", "timeout", "disconnected", "overloaded")


def attempt(label: str, fn, *args, tries: int = 4):
    """Call fn, retrying only when the error looks like a temporary server problem."""
    for i in range(1, tries + 1):
        try:
            return fn(*args)
        except Exception as e:
            if i == tries or not any(m.lower() in str(e).lower() for m in TRANSIENT):
                raise
            wait = 15 * i
            print(f"          {label} hit a temporary error, retry {i}/{tries - 1} in {wait}s", flush=True)
            time.sleep(wait)


def make_short(topic: str, style_name: str | None = None, preview: bool = True) -> Path:
    style = load_style(style_name)
    slug = re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:50] or "short"
    run = Path("production/runs") / slug
    run.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    def step(msg: str) -> None:
        print(f"[{time.time() - t0:5.0f}s] {msg}", flush=True)

    step("researching")
    research_file = run / "research.json"
    if research_file.exists():
        research_data = json.loads(research_file.read_text(encoding="utf-8"))
        print("          (reusing saved research)")
    else:
        try:
            research_data = attempt("research", build_research, topic)
        except ResearchError as e:
            raise SystemExit(f"Research failed: {e}")
        research_file.write_text(json.dumps(research_data, indent=2, ensure_ascii=False), encoding="utf-8")
    research = research_data["notes"]
    (run / "research.md").write_text(research, encoding="utf-8")
    kinds = Counter(s["type"] for s in research_data["sources"])
    print(f"          {len(research_data['sources'])} sources kept {dict(kinds)}")
    for w in research_data.get("warnings", [])[:3]:
        print("          warning:", w)

    step("writing script")
    script_file = run / "script.txt"
    if script_file.exists():
        script = script_file.read_text(encoding="utf-8")
        print("          (reusing saved script)")
    else:
        script = attempt("script", write_script, topic, research, style)
        script_file.write_text(script, encoding="utf-8")
    print(f"          {len(script.split())} words (target {style['script']['words_target']})")

    step("fact-checking script")
    fc = style.get("fact_check", {})
    claims_file = run / "claims.json"
    if claims_file.exists():
        report = json.loads(claims_file.read_text(encoding="utf-8"))
        print("          (reusing saved fact check)")
    else:
        script, report = attempt("fact check", verify_script, script, research_data, fc.get("max_repairs", 1))
        script_file.write_text(script, encoding="utf-8")
        claims_file.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        if report["repaired"]:
            for name in ("storyboard.json", "timed.json", "scout.json", "graphics.json", "packaging_base.md"):
                (run / name).unlink(missing_ok=True)
            print("          script was revised; later steps will be redone")
    print(f"          claims {report['counts']} | flagged {len(report['blocked'])}")
    if report["blocked"] and fc.get("strict"):
        raise SystemExit("Fact check failed in strict mode. See claims.json in the run folder.")

    step("directing")
    board_file = run / "storyboard.json"
    if board_file.exists():
        board = Storyboard.model_validate_json(board_file.read_text(encoding="utf-8"))
        print("          (reusing saved storyboard)")
    else:
        board = attempt("director", direct, topic, "short", script, style["pacing"])
        board_file.write_text(board.model_dump_json(indent=2), encoding="utf-8")
    data = build("short", board, ShotList(scenes=[]))
    print(f"          {len(data['scenes'])} scenes")

    step("voiceover and timing")
    gap = style["voice"]["pause_between_sentences_sec"]
    tag = "|".join(str(x) for x in (tts.ENGINE, getattr(tts, "KOKORO_VOICE", ""),
                                    getattr(tts, "KOKORO_SPEED", ""), tts.PIPER_VOICE, gap))
    timed_file = run / "timed.json"
    saved = json.loads(timed_file.read_text(encoding="utf-8")) if timed_file.exists() else None
    if saved and saved.get("tts_tag") == tag and Path(saved["audio_file"]).exists():
        data = saved
        print("          (reusing saved voiceover)")
    else:
        data = narrate(data, run / "audio", gap=gap)
        data["tts_tag"] = tag
        timed_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"          {data['total_sec']}s total")

    step("finding stock footage")
    scout_file = run / "scout.json"
    if scout_file.exists():
        plan = ScoutPlan.model_validate_json(scout_file.read_text(encoding="utf-8"))
        print("          (reusing saved footage plan)")
    else:
        plan = attempt("scout", plan_footage, data)
        scout_file.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
    data = fetch_footage(data, plan, run / "clips")

    needs = [s for s in data["scenes"] if not s.get("clip")]
    if needs:
        step(f"designing graphics for {len(needs)} scenes")
        graphics_file = run / "graphics.json"
        if graphics_file.exists():
            gplan = MotionPlan.model_validate_json(graphics_file.read_text(encoding="utf-8"))
            print("          (reusing saved graphics designs)")
        else:
            gplan = attempt("graphics", design_graphics, needs)
            graphics_file.write_text(gplan.model_dump_json(indent=2), encoding="utf-8")
        text_of_scene = {s["number"]: s["narration"] for s in data["scenes"]}
        titles = {s["number"]: s["title"] for s in data["scenes"]}
        guard_log = []
        for m in gplan.scenes:
            ctx = " ".join(text_of_scene.get(n, "") for n in (m.scene_number - 1, m.scene_number, m.scene_number + 1))
            spec, found = sanitize_spec(m.model_dump(), ctx, titles.get(m.scene_number, ""))
            guard_log += [f"scene {m.scene_number}: {x}" for x in found]
            for s in needs:
                if s["number"] == m.scene_number:
                    s["graphic"] = {"spec": spec}
        (run / "visual_guard.json").write_text(json.dumps(guard_log, indent=2), encoding="utf-8")
        if guard_log:
            print(f"          number guard fixed {len(guard_log)} item(s)")

    step("captions")
    words = json.loads((run / "audio" / "words.json").read_text(encoding="utf-8"))
    caps = caption_words(data["scenes"], words, data["narration_sec"])
    ass = run / "captions.ass"
    ass.write_text(build_ass(caps, data["aspect_ratio"], style["caption_style"]), encoding="utf-8")

    step("assembling " + ("preview" if preview else "full size"))
    video = assemble(data, run / "video" / ("preview.mp4" if preview else "final.mp4"),
                     ass, style["caption_style"], preview, True, style)

    step("packaging")
    base_file = run / "packaging_base.md"
    if not base_file.exists():
        pack = attempt("packaging", package, topic, "short", script, data["total_sec"])
        base_file.write_text(render_markdown(pack, "short"), encoding="utf-8")
    md = base_file.read_text(encoding="utf-8")
    md += "\n\n" + fact_check_markdown(report) + "\n\n" + sources_markdown(research_data)
    md += "\n\n## Credits\n" + "\n".join(credits(data) or ["(no stock footage used)"])
    (run / "packaging.md").write_text(md, encoding="utf-8")
    (run / "scenes.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    step(f"DONE -> {video}")
    return video