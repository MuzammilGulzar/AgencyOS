import json
import os
import re
import shutil
import time
from collections import Counter
from pathlib import Path

from ..agents.assembler import assemble, credits
from ..agents.director import direct
from ..agents.fact_research import ResearchError, build_research, sources_markdown
from ..agents.beat_planner import plan_beats
from ..agents.footage import _fallback_queries, choose_groups, fetch_backdrops, fetch_footage, plan_backdrops, scene_groups
from ..agents.video_planner import (VideoPlan, backdrop_requests, finalize, footage_pieces, moment_spec, plan_video,
                                    render_markdown as plan_markdown, stats as plan_stats)
from ..agents.motion_designer import design_graphics
from ..agents.pacing import merge_short_beats
from ..agents.packager import package, render_markdown
from ..agents.producer import build
from ..agents.scout import plan_footage_for
from ..agents.style_script import write_script
from ..agents.verifier import fact_check_markdown, verify_script
from ..agents.voiceover import narrate
from ..graph.video_models import BeatPlan, MotionPlan, ScoutPlan, ShotList, Storyboard
from ..motion.registry import enforce, text_share
from ..services import tts
from ..core.llm import active_model, use_fallback
from ..services.align import caption_words
from ..services.captions import build_ass
from ..services.cues import attach_cues
from ..services.datacheck import check_data_spec
from ..services.fit import fit_spec
from ..services.aigen import generate_missing
from ..services.flow import assign_looks, quality_gate
from ..services.deliver import clean_title, write_deliverables
from ..services.images import apply_images, credit_line
from ..services.qc import post_render_qc, verify_coverage
from ..services.scriptsheet import build_sheet, validate_sheet, write_sheet
from ..services.split import split_scenes
from ..services.factcheck import sanitize_spec
from ..styles import load_style

TRANSIENT = ("503", "504", "429", "UNAVAILABLE", "DEADLINE", "RESOURCE_EXHAUSTED",
             "timed out", "timeout", "disconnected", "overloaded")


def attempt(label: str, fn, *args, tries: int = 4):
    """Call fn, retrying only on temporary server problems. After two failures it tries the backup model."""
    for i in range(1, tries + 1):
        try:
            return fn(*args)
        except Exception as e:
            if isinstance(e, ResearchError) or i == tries or not any(m.lower() in str(e).lower() for m in TRANSIENT):
                raise
            if "PerDay" in str(e) or "per day" in str(e).lower():  # daily quota: waiting cannot help
                if use_fallback():
                    print(f"          daily quota used up, switched to backup model {active_model()}", flush=True)
                    continue
                raise SystemExit("Today's free quota for this model is used up. Set MODEL_FALLBACK in .env "
                                 "to another model, use a key from a new Google project, or try tomorrow.")
            if i >= 2 and use_fallback():
                print(f"          switched to backup model {active_model()}", flush=True)
                wait = 5
            else:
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
            for name in ("storyboard.json", "timed.json", "beats.json", "scout.json", "graphics.json",
                         "video_plan.json", "graphics_data.json", "packaging_base.md"):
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
    board = merge_short_beats(board, style["pacing"].get("min_beat_words", 7))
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

    step("cutting scenes to the sentences")
    n_before = len(data["scenes"])
    pc = style["pacing"]
    data = split_scenes(data, json.loads((run / "audio" / "words.json").read_text(encoding="utf-8")),
                        pc.get("piece_max_sec", 2.4), pc.get("piece_min_sec", 1.2))
    print(f"          {n_before} scenes -> {len(data['scenes'])} pieces")
    marker = run / "pieces.txt"   # the saved plans below belong to one particular cutting
    if not marker.exists() or marker.read_text() != str(len(data["scenes"])):
        for name in ("beats.json", "scout.json", "graphics.json", "graphics_data.json", "video_plan.json", "backdrops.json"):
            (run / name).unlink(missing_ok=True)
        shutil.rmtree(run / "clips", ignore_errors=True)
        shutil.rmtree(run / "bgclips", ignore_errors=True)
        marker.write_text(str(len(data["scenes"])))

    step("planning beats")
    beats_file = run / "beats.json"
    if beats_file.exists():
        bplan = BeatPlan.model_validate_json(beats_file.read_text(encoding="utf-8"))
        print("          (reusing saved beat plan)")
    else:
        bplan = attempt("beat planner", plan_beats, data, report["claims"])
    beats, blog = enforce(bplan.beats, data["scenes"], report["claims"], "short")
    bplan.beats = beats
    beats_file.write_text(bplan.model_dump_json(indent=2), encoding="utf-8")
    text, total = text_share(beats)
    print(f"          {total} beats, text cards {text}/{total}")
    for line in blog:
        print("          rule:", line)
    tangents = [b.scene_number for b in beats if b.tangent]
    if tangents:
        print(f"          warning: tangent beats (not needed to understand the topic): {tangents}")
    by_beat = {b.scene_number: b for b in beats}

    # ---- the plan: one look at the whole video before anything is searched or drawn
    pcfg = style.get("plan", {})
    use_plan = bool(pcfg.get("enabled", True)) and os.getenv("VIDEO_PLAN", "1") != "0"
    moments, plan_pieces = [], None
    if use_plan:
        step("planning the whole video (before anything is made)")
        plan_file = run / "video_plan.json"
        vplan = None
        if plan_file.exists():
            vplan = VideoPlan.model_validate_json(plan_file.read_text(encoding="utf-8"))
            print("          (reusing saved video plan; delete video_plan.json to plan again)")
        else:
            try:
                vplan = attempt("video plan", plan_video, data, by_beat, topic)
                plan_file.write_text(vplan.model_dump_json(indent=2), encoding="utf-8")
            except SystemExit:
                raise
            except Exception as e:   # no plan is not the end: the older per-piece stages still work
                print(f"          the video plan failed ({type(e).__name__}); using the per-piece stages instead")
                use_plan = False
        if use_plan:
            moments, plog = finalize(vplan, data, by_beat, pcfg)
            (run / "video_plan.md").write_text(plan_markdown(vplan, moments, data, plog, topic), encoding="utf-8")
            st = plan_stats(moments, data)
            print(f"          {st['pieces']} pieces | forms {st['forms']} | footage {st['footage_share']:.0%} of the time "
                  f"| {st['distinct_icon_sets']} different icon sets")
            for line in plog[:6]:
                print("          check:", line)
            if len(plog) > 6:
                print(f"          ... and {len(plog) - 6} more checks in video_plan.md")
            for w in vplan.missing_visuals[:3]:
                print("          wanted but cannot draw yet:", w)
            print(f"          plan written to {run / 'video_plan.md'}")
            plan_pieces = footage_pieces(moments)
            if os.getenv("PLAN_ONLY", "").lower() in ("1", "true", "yes"):
                print("          PLAN_ONLY is set: stopping here so you can read the plan.")
                return run / "video_plan.md"

    if use_plan:
        step("finding footage (only what the plan calls for)")
        groups = scene_groups(data)
        for s in data["scenes"]:
            s["bg"] = None
        chosen, bd_plan = backdrop_requests(moments, groups, _fallback_queries)
        print(f"          the plan wants footage for pieces {sorted(plan_pieces)} (parts {[g['id'] for g in chosen]})", flush=True)
        if chosen:
            data = fetch_backdrops(data, bd_plan, chosen, run / "bgclips", style.get("pacing", {}).get("backdrop_dim", 0.5))
        fcfg = {**style.get("footage", {}), "plan_footage": plan_pieces}
    else:
        step("finding stock footage")
        scout_file = run / "scout.json"
        if scout_file.exists():
            plan = ScoutPlan.model_validate_json(scout_file.read_text(encoding="utf-8"))
            print("          (reusing saved footage plan)")
        else:
            plan = attempt("scout", plan_footage_for, data, beats)
            scout_file.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
        data = fetch_footage(data, plan, run / "clips", by_beat)

        step("finding backdrop footage (only where the story needs it)")
        fcfg = style.get("footage", {})
        groups = scene_groups(data)
        chosen = choose_groups(groups, by_beat, fcfg.get("max_group_share", 0.5), fcfg.get("min_need", 2))
        print(f"          footage planned for parts {[g['id'] for g in chosen]} of {len(groups)}; "
              "the other parts are drawn graphics", flush=True)
        for s in data["scenes"]:
            s["bg"] = None
        if chosen:
            bd_file = run / "backdrops.json"
            bd_plan = None
            if bd_file.exists():
                bd_plan = ScoutPlan.model_validate_json(bd_file.read_text(encoding="utf-8"))
                if {g["id"] for g in chosen} <= {r.scene_number for r in bd_plan.scenes}:
                    print("          (reusing saved backdrop plan)")
                else:
                    bd_plan = None
            if bd_plan is None:
                try:
                    bd_plan = attempt("backdrops", plan_backdrops, data, chosen, topic)
                    bd_file.write_text(bd_plan.model_dump_json(indent=2), encoding="utf-8")
                except Exception as e:   # a video without backdrops is still a video: the graphics carry it
                    print(f"          backdrop plan failed ({type(e).__name__}); scenes will use the plain background")
                    bd_plan = ScoutPlan(scenes=[])
            data = fetch_backdrops(data, bd_plan, chosen, run / "bgclips", style.get("pacing", {}).get("backdrop_dim", 0.5))
    gcfg = dict(style.get("generate", {}))
    if os.getenv("GENERATE_CLIPS", "").lower() in ("1", "true", "yes"):   # switch on from the shell, no file edit needed
        gcfg["enabled"] = True
        gcfg["max_clips"] = int(os.getenv("GENERATE_MAX_CLIPS", gcfg.get("max_clips", 2)))
    if gcfg.get("enabled"):
        step("generating clips where stock footage has nothing (optional)")
        data = generate_missing(data, by_beat, gcfg, run / "genclips", run / "gen.json", plan_pieces)
    print(f"          {sum(1 for x in data['scenes'] if x.get('bg') or x.get('clip'))}/{len(data['scenes'])} scenes have footage available")

    image_credits: list[str] = []
    if use_plan:
        icfg = style.get("images", {})
        if icfg.get("enabled", True) and os.getenv("REAL_IMAGES", "1") != "0":
            wanted = sum(1 for m in moments for q in getattr(m, "images", []) if q)
            step(f"finding real pictures for the things named ({wanted} asked for)")
            ilog: list[str] = []
            used = apply_images(moments, Path("production/cache/images"), int(icfg.get("max_per_video", 6)), ilog)
            for line in ilog:
                print("          ", line)
            print(f"          {len(used)} real images found and ready (cached in production/cache/images)")
            image_credits = sorted({credit_line(u) for u in used})
            (run / "images.json").write_text(json.dumps(used, indent=2, ensure_ascii=False), encoding="utf-8")

    needs = [s for s in data["scenes"] if not s.get("clip")]
    designed, to_design = [], needs          # (scene number, spec) pairs, and the scenes still to be designed
    if use_plan:
        planned = {m.scene_number: moment_spec(m) for m in moments}
        designed = [(s["number"], planned[s["number"]]) for s in needs if planned.get(s["number"])]
        to_design = [s for s in needs if not planned.get(s["number"])]
        print(f"          {len(designed)} graphics come straight from the plan; {len(to_design)} need a number or chart design")
    if to_design:
        step(f"designing graphics for {len(to_design)} scenes")
        graphics_file = run / ("graphics_data.json" if use_plan else "graphics.json")
        if graphics_file.exists():
            gplan = MotionPlan.model_validate_json(graphics_file.read_text(encoding="utf-8"))
            print("          (reusing saved graphics designs)")
        else:
            gplan = attempt("graphics", design_graphics, to_design, by_beat)
            graphics_file.write_text(gplan.model_dump_json(indent=2), encoding="utf-8")
        designed += [(m.scene_number, m.model_dump()) for m in gplan.scenes]
    if designed:
        text_of_scene = {s["number"]: s["narration"] for s in data["scenes"]}
        titles = {s["number"]: s["title"] for s in data["scenes"]}
        guard_log = []
        from_plan = {n for n, _ in designed[:len(designed) - (len(gplan.scenes) if to_design else 0)]}
        for num, raw in designed:
            ctx = " ".join(text_of_scene.get(n, "") for n in (num - 1, num, num + 1))
            spec, found0 = check_data_spec(raw, ctx, titles.get(num, ""))
            if num in from_plan:      # the planner's own guards already ran (labels grounded, text from the narration)
                found = found2 = []
            else:
                spec, found = sanitize_spec(spec, ctx, titles.get(num, ""))
                spec, found2 = fit_spec(spec, text_of_scene.get(num, ""), titles.get(num, ""))
            guard_log += [f"scene {num}: {x}" for x in found0 + found + found2]
            for s in needs:
                if s["number"] == num:
                    s["graphic"] = {"spec": spec}
        (run / "visual_guard.json").write_text(json.dumps(guard_log, indent=2), encoding="utf-8")
        if guard_log:
            print(f"          number guard fixed {len(guard_log)} item(s)")

    looks = assign_looks(data, by_beat, fcfg)
    print(f"          looks {dict(Counter(looks))}")

    step("syncing animation to the narration")
    synced = attach_cues(data, json.loads((run / "audio" / "words.json").read_text(encoding="utf-8")))
    print(f"          {synced} graphic scene(s) timed to the voice")

    step("quality gate")
    qcfg = style.get("quality", {})
    card = quality_gate(data, qcfg)
    (run / "quality.json").write_text(json.dumps(card, indent=2), encoding="utf-8")
    print(f"          score {card['score']}/100 {'PASS' if card['passed'] else 'BELOW TARGET'} | "
          f"avg scene {card['avg_scene_sec']}s | footage {card['footage_share']:.0%} | looks {card['looks']}")
    for line in card["fixed"]:
        print("          fixed:", line)
    for line in card["issues"]:
        print("          issue:", line)
    if qcfg.get("strict") and not card["passed"]:
        raise SystemExit("Quality gate failed in strict mode. See quality.json in the run folder.")

    sheet = build_sheet(data, by_beat, style, topic, report)
    write_sheet(run / "production_script.json", sheet)
    for problem in validate_sheet(sheet):
        print("          script sheet warning:", problem)

    step("captions")
    words = json.loads((run / "audio" / "words.json").read_text(encoding="utf-8"))
    caps = caption_words(data["scenes"], words, data["narration_sec"])
    ass = run / "captions.ass"
    ass.write_text(build_ass(caps, data["aspect_ratio"], style["caption_style"]), encoding="utf-8")

    step("render gate: checking that every moment of the timeline has a picture")
    cov = verify_coverage(data, run / "coverage.json")
    for line in cov["repaired"]:
        print("          repaired:", line)
    print(f"          coverage OK for {cov['scenes']} scenes, {cov['total_sec']}s (hash {cov['hash']})")

    step("assembling " + ("preview" if preview else "full size"))
    video = assemble(data, run / "video" / ("preview.mp4" if preview else "final.mp4"),
                     ass, style["caption_style"], preview, True, style)

    step("checking the finished video")
    qc = post_render_qc(video, data["total_sec"], data["aspect_ratio"], preview, run / "qc.json")
    print(f"          {'QC PASSED' if qc['passed'] else 'QC FOUND PROBLEMS'} | {qc['info']}")
    for line in qc["issues"]:
        print("          qc:", line)
    if qcfg.get("qc_strict") and not qc["passed"]:
        raise SystemExit("Post-render QC failed in strict mode. See qc.json in the run folder.")

    step("packaging")
    base_file = run / "packaging_base.md"
    if not base_file.exists():
        pack = attempt("packaging", package, topic, "short", script, data["total_sec"])
        base_file.write_text(render_markdown(pack, "short"), encoding="utf-8")
    md = base_file.read_text(encoding="utf-8")
    md += "\n\n" + fact_check_markdown(report) + "\n\n" + sources_markdown(research_data)
    md += "\n\n## Credits\n" + "\n".join((credits(data) + image_credits) or ["(no stock footage or images used)"])
    (run / "packaging.md").write_text(md, encoding="utf-8")
    (run / "scenes.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    step("thumbnail, attribution and deliverables")
    dl = write_deliverables(run, video, data, qc, clean_title(topic), preview)
    print(f"          ready to upload: {dl['ready_to_upload']} | AI clips to disclose: {dl['disclose_synthetic']} | deliverables.json")

    step(f"DONE -> {video}")
    return video