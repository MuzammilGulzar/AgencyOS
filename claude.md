# CLAUDE.md: project memory for the faceless video engine

Read this first, then STATUS.md (current state, problems, next goals). Update both at the end of every work session.

## What this project is
An automated faceless video engine. A topic goes in; a researched, fact-checked, narrated, captioned MP4 and its
packaging come out. Shorts (9:16, 30-90 s) first; long-form (16:9, 8-40 min) only after Shorts are good. The look is
a documentary explainer in the spirit of Dhruv Rathee, Curious Cobra, Willpower Star and Great Ideas Great Life:
original, never a copy of any channel's visuals, wording or branding. English now; Hinglish later (the `language`
setting exists). The owner will record their own voice later; keep the current TTS voice for now.

## The owner's two briefs (binding; they define "good")
1. **AI Documentary Scriptwriter Agent**: Shorts shape HOOK > CURIOSITY > CONTEXT > REVELATION > PAYOFF > ENDING;
   conversational, no filler or generic AI language, no clickbait; verified facts only; production-ready scene output
   with separate narration, visual, motion and audio fields; configurable format, duration, language, tone, audience.
   Long-form (COLD OPEN > ... > CONCLUSION) WAITS until Shorts are finished.
2. **AI Visual Scene Director Agent**: understand the narration before designing the scene; visuals explain, not
   decorate; image prompt and video prompt kept separate; camera movement and subject motion separate; continuity and
   one visual identity; no repeated visuals; validate before returning; machine-readable JSON.
Both are implemented for Shorts by extending the existing agents, NOT by building a new pipeline.

## Other binding rules
- Facts, statistics and dates are verified. Never invent numbers.
- Footage is used only where a scene NEEDS it (`services/flow.py footage_need`, at most ~40% of scenes); everything else is a drawn graphic on the plain background. Every second must be need-based.
- Prefer footage, animated diagrams, maps, timelines and charts over text cards. Review real rendered videos after
  each phase. Typography follows Instagram Reels / Shorts conventions.
- Preserve existing architecture, function names and interfaces. No Blender. No local AI-video requirement.
- Open-source and locally runnable first; say clearly when something is free but proprietary.
- Work phase by phase, with the owner's approval before each phase. Do not rewrite working code without a strong reason.
- The graphics must match what the narrator says at the moment he says it.

## Environment
Windows 10, PowerShell, Python 3.12, venv. Project `C:\\Users\\HP\\Desktop\\agency\\backend` (run from `backend`).
i5-8250U, 7.9 GB RAM, MX110 2 GB. No torch, no GPU generation. Gemini via langchain; keys in `backend/.env`
(MODEL_NAME, optional MODEL_FALLBACK, GOOGLE_API_KEY, Pixabay/Pexels keys). NEVER paste or commit `.env`; check any
file shared for keys. The owner's script is named `run_shorts.py` (docs may say `run_short.py`).

## Pipeline (plain Python in `app/pipeline/short.py`; each stage caches to `production/runs/<slug>/`)
research -> script -> fact check -> storyboard (director) -> merge short beats (`pacing.py`) -> voice and timing
(`narrate`, Whisper word timestamps in `audio/words.json`) -> cut scenes to sentences (`services/split.py`) -> beat plan
(`beat_planner.py`, `motion/registry.py enforce`) -> footage plan and fetch (`scout.py`, `footage.py`) -> graphics
(`motion_designer.py`, then `datacheck`, `sanitize_spec`, `fit_spec`) -> narration cues (`services/cues.py`) ->
`production_script.json` (`services/scriptsheet.py`) -> captions (ASS) -> assemble (`assembler.py`, `render.py`,
`sound.py`) -> packaging. Deleting a stage's file in the run folder redoes that stage. LangGraph in `graph/builder.py`
is legacy and unused.

## File map
- `app/core/llm.py`: the ONLY place that calls the text model (the one other outside call is `services/aigen.py`, optional video generation, OFF by default). Disk cache (`production/llm_cache`), free preflight, circuit
  breaker (stop after 2 failures in a row), 40-request cap, no hidden retries, model fallback, request counter.
- `app/agents/`: `style_script.py` (scriptwriter + `scriptcheck`), `fact_research.py`, `verifier.py`, `beat_planner.py`,
  `scout.py`, `footage.py`, `motion_designer.py`, `pacing.py`, `assembler.py`. Owner's files not in every copy:
  `director.py`, `voiceover.py`, `packager.py`, `producer.py`.
- `app/services/`: `split`, `cues`, `fit`, `datacheck`, `scriptcheck`, `scriptsheet`, `captions`, `sound`, `stock`;
  owner's: `tts`, `align`, `factcheck` (number guard `sanitize_spec`), `tools/search.py`, `styles`.
- `app/motion/`: `theme` (TYPE scale, themes), `utils` (Ctx, safe zones), `templates` (title_card, big_number,
  bullet_reveal, bar_chart, cta_card, diagram[flow, fan_in, fan_out, pick, compare], timeline, donut, line_chart),
  `registry` (visual rules), `render` (frames to FFmpeg, punch-in zoom).
- `app/graph/video_models.py`: Pydantic models (Scene, Storyboard, Beat, BeatPlan, MotionSpec, ...).
- `ref_style.json`: script, pacing and sound settings. `tools/review.py`: report and contact sheet for a run.

## Conventions
- Give the owner WHOLE files to replace, never partial pastes; list exactly which files changed.
- Make ONE well-thought change, not a series of patches. Do not touch `short.py` unless necessary.
- Never spend model requests casually: the free tier is 20 per day per model and a video costs about 15. Prefer plain-code
  checks to model calls; batch calls; cache. Say what a change costs in requests.
- Verify before claiming: run tests, render frames, say plainly what was NOT tested (the sandbox cannot run the owner's
  full pipeline, models, or live APIs).
- Hand-written word lists (`fit.py`, `scriptcheck.py`) must be general, not copied from one video.

## Commands
`python run_shorts.py "topic"` (add `full`). Review: `python tools/review.py "<topic or slug>"`.
Tests: `python -m tests.test_beats | test_typography | test_cues | test_fit | test_script | test_footage`.

## Rules added 2026-12-19
- Plan before making: `app/agents/video_planner.py` decides every piece's picture (form, noun labels from the narration, meaningful icons, footage yes/no) BEFORE footage is searched or graphics are drawn; code checks the plan and it drives the later stages. `PLAN_ONLY=1` stops after writing `video_plan.md`.
- Never add a sound on every animated step. The step "pop" is off; one soft whoosh per story part at most.
- Labels are nouns the narrator says, never verbs, adverbs or fragments. Diagram boxes carry icons. Do not reuse a stale `graphics.json` for a new design: plan mode caches only data pieces in `graphics_data.json`.
- Render gate: never render without `verify_coverage` passing; never silently export a video with a visual gap. Check the finished file with `post_render_qc`.
- Text pictures (chat, panel, checklist) use only words from the narration; carried elements are never re-animated.

## Real pictures for nouns (owner's requirement, 2026-12-21)
- When a label names a real thing, the picture should be a real image of it, not a drawn icon: "brain" -> a brain image (PNG), "network" -> a network image, a named scientist -> an image of that person, a microscope -> a microscope.
- Drawn icons (app/motion/icons.py) stay as the fallback when no good image is found. Never leave a slot empty.
- Images must come from sources with a clear licence (Wikimedia Commons, Openverse, NASA and similar public-domain archives; Pexels/Pixabay for stock). Keep the source, author and licence for every image in attribution.json. A named person is shown ONLY if an openly licensed portrait exists; otherwise draw a neutral silhouette with the name.
- Cache every image by search term; never fetch the same term twice. The plan decides which labels get images (planner field `image_query`), plain code fetches and checks them (size, aspect, not a logo or text page).