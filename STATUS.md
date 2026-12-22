# Project status and roadmap

Last updated: 2026-12-13 (second update of the day). Update this file at the end of every work session.

## What we are building
A faceless video engine: a topic goes in, a finished MP4 plus packaging comes out. Research, a fact-checked script,
a storyboard, narration, visuals (footage, animated diagrams, charts), captions and sound. Shorts (9:16, 30-90 s)
first; long-form (16:9, 8-40 min) after Shorts are good. The look is a documentary explainer in the spirit of
Dhruv Rathee, Curious Cobra, Willpower Star and Great Ideas Great Life, but original. Open-source, locally runnable
tools first. No Blender, no local AI video generation (the PC has no GPU for it: i5-8250U, 7.9 GB RAM, MX110).

## Where we are
The Shorts pipeline runs end to end. Reviewed topics: random forest, neural networks (owner: "awesome"), LLMs and
nail polish (owner: visuals and voice do not match, slow, music bad: see Open problems).

| Phase | State |
|---|---|
| 0 Facts and fixes | DONE |
| 1 Foundation (beat planner, registry, typography) | DONE |
| 2 Data graphics | MOSTLY: diagrams, big number, bar chart, timeline, donut, line chart. Missing: maps, persistent diagram, per-node icons |
| 3 Footage | PARKED by owner, but the matching was tightened on 2026-12-13 (one batch request judges all clips) |
| 4 Long-form and evidence | not started (waits until Shorts are good) |
| 5 Sync and sound | PARTLY: narration-synced step cues, soft tick sounds, sentence-sized scenes, punch-in motion. Missing: music dips, transitions by role, word-level key-term visuals |

## Done since 2026-12-09
- Cue-synced animation: `services/cues.py` matches each diagram label to the word timestamps (`attach_cues`);
  templates take step times from `cues`/`cues2`; the assembler shifts them across crossfades; ticks in `sound.py`.
- `services/fit.py`: diagram labels must come from the scene's own narration; invented labels, repeats and
  unsuited layouts are repaired in code (no model request).
- `services/split.py`: scenes are cut at sentence ends and commas using the word timestamps; no fragments.
- `render.py`: punch-in and slow drift on every scene.
- Scriptwriter brief (Shorts): `agents/style_script.py` HOOK > CURIOSITY > CONTEXT > REVELATION > PAYOFF > ENDING,
  audience and duration settings, silent self-check list; `services/scriptcheck.py` code checks with one repair
  request only when they fail; `services/scriptsheet.py` writes `production_script.json` per run.
- Visual Scene Director brief (Shorts): every beat carries image_prompt, video_prompt, camera_movement,
  subject_motion, composition_lighting and sound_ambience (same single planner request); exported in the sheet.
  The prompts are for a tool that can generate; nothing here generates images or video.
- Request protection (`core/llm.py`): disk cache of every answer, free preflight check, stop after two failures in
  a row, 40-request cap per run, no hidden retries, longer timeout, waits out network drops. Research waits for
  the internet. A run now prints `[model requests this run: N | answered from cache: M]`.
- No background music by default (the synthetic pad was removed); drop a licensed track into `assets/music`.

## Update 2026-12-14 (from the "what is socialism?" run on Groq)
Found: the plan and graphics came back truncated (16 of 22 beats, 14 of 19 graphics), leaving blank "none" scenes;
the fact check flagged 6 claims and the script shipped with them; the script was hedged filler; one stock clip was
used twice; the owner's split.py and video_models.py were older than ours (check with `python tools/check_install.py`).
Fixed: beat plan and graphics are checked for coverage (missing scenes re-asked, then a plain beat or graphic);
`verifier.py` treats illustrations as analogies and cuts sentences that stay unsupported; `scriptcheck.py` flags
hedging and vague filler; `footage.py` never reuses a clip; Groq calls use low reasoning effort and a 6000-token
answer budget. Still open: weak visuals (icons are decorative, text repeats the caption), 3-4 s per visual.

## Problems we are facing right now (2026-12-13)
**Quality (what the owner sees in videos)**
1. Voice and picture do not match closely enough. Labels invented by the model, wrong stock footage and repeated
   diagrams were the main causes; fixes are in (`fit.py`, batch footage check, diagram run limit) but NOT yet seen in a video.
2. Too slow for Shorts. A scene is now a whole sentence (3-4 s) with one picture. Viewers expect a change about every
   second. Planned: key-term visuals tied to word timestamps, more footage, sound effects by beat role.
3. The script reads like an encyclopedia on thin sources (nail polish). The new scriptwriter prompt is not yet verified
   on a fresh topic, and code checks cannot measure storytelling. Check that `style_script.py` contains `SHORT_STAGES`.
4. Stock footage (Pixabay) is weak for technical topics. Wrong footage is now replaced by a graphic, which means more
   graphics. Footage work is parked by the owner but this affects every video.
5. Background music was bad: removed. A licensed track in `assets/music` is the owner's choice to add.

**Operations (what blocks running at all)**
6. Gemini free tier: 20 requests per day per model; a video costs about 15; a new key in the SAME Google project shares
   the quota. 503 "high demand" errors on `gemini-3.6-flash` come and go. Needs billing, a new project, or MODEL_FALLBACK.
7. Slow or dropping internet caused repeated temporary errors and wasted requests. Mitigations built: preflight check,
   stop after two failures in a row, waits for the connection, longer timeout, request cap and cache. Not proven live.
8. Free web search (DuckDuckGo/Brave scraping) is unreliable; research falls back to Wikipedia and arXiv. Consider the
   Brave Search API.

**Engineering**
9. The sandbox cannot run the full pipeline, models or live APIs; most checks are offline tests and still frames.
10. Hand-written English word lists in `fit.py` and `scriptcheck.py` are only proven on three topics.
11. The AI-image/video prompts (Visual Director brief) are exported but nothing generates from them: no GPU.
12. Stray files: `tests/text1.py`, `app/tools/voice_lab.py`, empty `app/main.py`. `run_shorts.py` vs `run_short.py`.

## How we got here (short history)
Blog agent, then the video agents and a creative-direction plan (phases 0-5). Phase 0 facts and fixes; Phase 1 beat
planner, registry, typography and themes; Phase 2 diagrams, timeline, donut, line chart; Phase 3 footage (parked);
Phase 5 cue-synced animation and sound. Then three reviews showed mismatch and slowness, and a long fight with API
limits and network errors produced the request-protection layer. The owner then supplied the two briefs (scriptwriter,
visual director), implemented for Shorts on 2026-12-13.

## Owner's rules (binding)
- The planner understands what each part of the narration EXPLAINS and chooses visuals by purpose.
- Facts, statistics and dates are verified. Shorts and long-form are designed in from the start.
- Prefer cinematic footage, animated diagrams, maps, timelines and charts over text cards.
- Review real rendered videos after each phase. Keep existing architecture and function names.
- Keep the current voice; English only now, Hinglish later. Phase by phase, with approval before each phase.
- Follow the owner's two briefs: AI Documentary Scriptwriter Agent and AI Visual Scene Director Agent.
  Long-form waits until Shorts are finished.

## Next goals (in order)
1. Run a fresh topic with everything installed; check the script reads as a story and the visuals match the voice.
2. Faster pace for Shorts: key-term visuals tied to word timestamps; sound effects by beat role.
3. Reopen footage (owner decision): better candidates and a live check.
4. Phase 2 leftovers: maps, persistent diagram, per-node icons.
5. Phase 4 long-form, then FastAPI and frontend, Hinglish, the owner's own voice.

## Commands
- Make a video: `python run_shorts.py "topic"` (add `full` for full size).
- Delete a stage's file in `production/runs/<slug>/` to redo it: research.json, script.txt, claims.json,
  storyboard.json, timed.json, beats.json, scout.json, graphics.json. Delete `production/llm_cache` to force fresh answers.
- Tests: `python -m tests.test_beats`, `test_typography`, `test_cues`, `test_fit`, `test_script`, `test_footage`.

## Update 2026-12-15 — fast, graphics-heavy flow
- New look system (`app/services/flow.py`): every scene is `broll` (clean footage + pill callout), `overlay` (graded footage backdrop + graphic) or `graphic`. Camera moves per scene.
- Backdrop footage: `plan_backdrops` (1 request) + `fetch_backdrops`; clips never repeat. Graded by `Backdrop` (dim, tint, vignette).
- New `icon_row` template and 19 procedural icons (`app/motion/icons.py`); `broll` callout template.
- Pace: pieces 1.2–2.4 s with phrase-level cuts; chunked planning (9 scenes per request) with coverage re-asks and plain fallbacks.
- Quality gate (`quality.json`): score/100 for pace, footage share, text-card share, repeats, untimed graphics. Strict mode in `ref_style.json` quality.strict.
- Fact check now cuts unsupported sentences; Groq fallback in llm.py.
- Not tested live: Groq/Google, stock APIs, full pipeline. Offline e2e render only.

## Update 2026-12-17 — review of the first graphics-heavy run
- Finding: in the owner's run the footage behind the graphics did not show (frames showed the plain gradient). Cause not confirmed from files alone; likely missing/undecodable bgclips. Now: backdrop clips are validated (size + ffmpeg decode, next candidate tried), progress is printed, the assembler prints a note when a clip file is missing, and the quality gate no longer counts missing files as footage.
- Labels: plain dashes, light-verb labels dropped, repeated labels merged, steps follow the sentence order; one-step flows become one big badge.
- Icons: coin is a coin stack; new bread and wrench icons; more hint words.
- Variety: single-badge scenes can become clean-footage shots (up to 40%); icon_row never twice in a row, at most 55%.
- Hyphen fix in split ("non -market" -> "non-market"); "not" counts as contrast for versus.

## Update 2026-12-18 — footage only where needed; optional generated clips
- Owner feedback: too many background clips. Now footage is need-based: `footage_need(beat)` (role hook/establish/emotional, concrete, planner chose footage, minus tangent/graphic-led) decides which story parts get footage at all (`choose_groups`, nothing downloaded for the rest), and `assign_looks` keeps footage only on single-label scenes or strong needs, capped at 40% of scenes. Other scenes: drawn graphic on the plain animated background; bare text cards become one-badge icon scenes.
- Quality gate: footage share is a range (15%-50%), no demand for a clip behind every scene.
- Optional generation (`services/aigen.py`): Google Gemini Omni Flash (`gemini-omni-1.1-flash`; Veo 3.1 previews were shut down 2026-10-22). OFF by default; enable with ref_style.json "generate": {"enabled": true} or the env var GENERATE_CLIPS=1. Only for needed scenes that found no stock clip, capped (max_clips 2), cached, failures logged in gen.json and not repeated, quota/billing errors pause generation. Needs billing; price of Omni not confirmed from docs; NOT tested against the live API. Clips are SynthID-watermarked; disclose as synthetic content when uploading.
- Test with fake video model: tests/test_gen.py.

## Update 2026-12-19 — plan first; sound fix; stricter graphics
- Owner feedback: the video got worse (graphics were word fragments in text-list boxes on one identical background), agents were under-used, and the "popping" sound was the worst part.
- Cause found: the old per-piece designer was told to copy narrator fragments, saved `graphics.json` from an older run was silently reused, and a soft "pop" was mixed in on every animated step (up to 80 per video) plus a whoosh on every third cut.
- Sound: the step pop is OFF (`sound.ticks` false in ref_style.json; also ignored if an old file lacks it). One soft whoosh only where the story changes part. With no music file the audio is the voice alone.
- New stage `app/agents/video_planner.py` (runs after the beat planner, before footage and graphics): ~1 request per 12 pieces. Per piece it chooses a form (badge, transfer, together, versus, steps, data, footage, title), noun labels taken from the narration, icons that mean the labels, and a one-line reason. Plain code then checks it: legal icons, no verb/adverb labels, labels grounded in the sentence, footage capped (35%) and only for filmable things, titles rare and never the hook, no repeated icon pairs, every piece covered. Writes `video_plan.json` (editable) and `video_plan.md` (readable).
- The plan DRIVES the rest: parts with footage pieces get backdrop searches from the plan's own queries (replaces the scout and backdrop-planning requests); every other graphic comes straight from the plan; only `data` pieces still go to the old graphics designer (cached as `graphics_data.json`). `assign_looks` cfg `plan_footage` keeps footage only on pieces the plan asked for. `generate_missing(..., want=)` generates only for plan footage pieces that found no stock clip.
- `PLAN_ONLY=1` stops after writing the plan so it can be approved. `VIDEO_PLAN=0` (or ref_style "plan": {"enabled": false}) returns to the older per-piece stages. If the plan request fails the pipeline falls back automatically.
- Graphics: diagram flow boxes now each have their own icon (and keep icons when an icon row is turned into a diagram); the plain background has four motifs (glows, drifting dots, rings, light bars) that change per story part.
- Quality gate: new checks for verb/adverb labels, the same pictures as the scene before, and low icon variety.
- Missing visuals the planner asks for are listed in video_plan.md: that is the backlog for new templates (maps, splits/pies, crowds).
- Tested offline: tests/test_plan.py (fake model with deliberate mistakes), test_flow, test_gen and the older tests; a 10-piece render showed the new backgrounds; the bed audio showed no pops. NOT tested: live model requests for the plan, the full pipeline on your machine.

## Update 2026-12-20 — reference-driven building blocks, render gate, QC
- Six reference videos studied (see REFERENCES.md): every picture is a mock-up of the topic with real words, built step by step, with a step chip and progress bar. Plus the owner's video_generation_profile.json (coverage gate, QC, realistic documentary look).
- New picture types (`app/motion/templates.py`): `chat` (question left, answers right, red when wrong, green when right), `panel` (app/prompt/note window, one highlighted line), `checklist` (rows ticked or crossed). Planner forms chat, panel, checklist; their words must be copied from the narration (grounded).
- Build-up: planner flag `builds_on_previous`; `_build_up()` merges the labels of consecutive pieces of one part and one form family and sets `carry`; the renderer shows carried elements instantly (no re-animation). A built-up flow of 4-5 becomes a diagram with icons.
- Step chip (part title) and progress bar on every graphic scene (`render._chrome`; style key `chrome`).
- `app/services/qc.py`: `verify_coverage` BEFORE render (gap > 1 s, zero-length, unknown picture type block the render and list scene numbers and times; missing clip files repaired to the designed background; report hashed so an old report is never accepted -> coverage.json) and `post_render_qc` AFTER (duration, size, fps, codecs, black frames, frozen frames, silence, clipping -> qc.json). `quality.qc_strict` makes a QC failure stop the run. No automatic re-render yet.
- Tools: `tools/ref_sheet.py` makes a study kit from a reference video.
- Tested offline: tests/test_build.py (build-up, text forms, gate), test_plan, test_flow, test_gen, cues, fit; sample render frames viewed. NOT tested: live planner with the new forms, full pipeline, documentary family (maps, archival) which is not built yet.
- 2026-12-20 plan review (federated learning): found the core mechanism drawn as unrelated icons, three near-identical phone footage pieces, 6 s and 5 s single pictures, weak icons (battery as a bulb, phone as "data"), a one-row checklist, an abstract label ("focus"). Fixes: 7 new icons (phone, server, cloud, battery, wifi, key, eye) with hint words; abstract labels dropped; one-row checklist becomes a badge; the same filmed subject max twice (first and last kept); pieces over 3.6 s that hold one picture are logged in the plan; build-up may continue into the next part (consecutive pieces only); planner prompt rules 4b/4c (long pieces must develop; draw the core mechanism as ONE growing diagram).

## 2026-12-20 (memory plan review)
- Plan for "how do we remember things?" was 18 single badges with arbitrary icons (heart=hippocampus, gear=hub, person=neuron).
- Added brain and neuron icons (+hint words; removed "long"/"new" hints that mis-matched). A loose metaphor icon never overrides a hint match.
- Three single badges in a row now chain into one growing picture. Prompt rule 4d added.
- Still missing: timeline form (seconds -> hours -> years), brain/diagram pictures for science topics, animated maps.
- Memory plan v2: brain used for everything. Added archive icon (memory/store), icon_options(), no two identical icons inside one growing diagram.

## 2026-12-21 (timeline + packaging)
- NEW form `timeline` in the video plan: labels = time marks said aloud (seconds, hours, years), roles = event at each mark, builds up across consecutive pieces (first piece needs 2 marks, else badge). Template `timeline` shows words from items2 instead of years; spacing fixed so it never jumps; cues use the mark words.
- NEW `app/services/deliver.py`: thumbnail.png (clean designed background; filmed frame only if piece 1 is footage), attribution.json (stock credits + AI-clip disclosure), deliverables.json (ready_to_upload only if QC passed and not a preview). Called after packaging in short.py.
- Tests: test_timeline.py, test_deliver.py. Not tested: live planner choosing timeline, real final render.

## 2026-12-21 requirement recorded: real images for nouns
- Owner wants labels like brain, network, a scientist's name shown as a real image (PNG), not only drawn icons. BUILT (see next note). Design in CLAUDE.md ("Real pictures for nouns"). Needs: planner field image_query, an image fetcher (Commons/Openverse/Pexels) with licence capture, cache, fallback to icons, template support to draw an image in place of an icon, attribution entries.

## 2026-12-21 real images for nouns (built)
- Planner field `images` (one search per label, '' keeps the icon). Guards: only badge/transfer/together/versus/steps; abstract words (-tion, -ment, -ing... and the ABSTRACT list) never get one; a named person must be in the narration; carried pictures keep their image.
- NEW app/services/images.py: Wikimedia Commons then Openverse; licences CC0, public domain, CC BY, CC BY-SA only; person portraits need the full name in the file title/description; cached by search term (also "nothing found"); network errors never stop the video. Cache: production/cache/images.
- short.py: step "finding real pictures" after footage; images.json + credits in packaging.md + attribution.json. Style key `images: {enabled, max_per_video}`; env REAL_IMAGES=0 turns it off.
- Templates: icon "img:<file>|<icon>" draws the photo (round in a badge, rounded square in a diagram box); missing file falls back to the drawn icon.
- Tested offline with fake web answers + a rendered sample. NOT tested: the real Commons/Openverse answers, image quality/relevance for real queries.