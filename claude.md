# Faceless video engine: project context

This is the owner's existing AI video production engine. It turns a topic into a researched,
fact-checked, narrated, captioned, faceless video. Shorts work today; long-form documentaries are
next. Extend it incrementally. Do not rebuild it, and do not rename existing functions or break
existing interfaces without a strong reason and the owner's approval.

@STATUS.md

## 1. What we are building

An original faceless format: a documentary mixed with a modern educational explainer. The owner takes
creative inspiration from four channels (Dhruv Rathee, The WillPower Star, The Curious Cobra, Great
Ideas Great Life) but does NOT want to copy any of them: no copied branding, footage, voice, music or
layouts. Claude cannot watch videos, so the written brief below is the source of truth. If you need to
know what a reference looks like, ask for screenshots, a `tools.style_pack` report or a description.
Never invent facts about the reference channels.

Qualities: cinematic but informative, realistic not cartoonish, motion-heavy not static, visually rich
but not cluttered, easy to understand. It must never feel like a slideshow with AI narration: every
visual needs a purpose tied to what the narration is explaining.

Formats (both must be designed in from the start, never bolted on later):
- Shorts: 30-90 s, vertical 9:16. Immediate hook, question or surprising fact, quick context, main
  explanation, reveal or conclusion. Fast pacing, but always understandable.
- Long-form: 8-40 min, landscape 16:9. Hook, context and background, main narrative, deeper
  explanation and analysis, major revelation or turning point, conclusion. No "Hello everyone".

Visual vocabulary (the engine chooses per narration segment, based on what is being explained):
cinematic footage and B-roll; historical and reconstruction visuals (always labelled "illustrative
reconstruction", never passed off as real footage); animated maps (zoom, routes, borders, labels);
data charts (bars, lines, donut, comparisons, counters); animated process diagrams and flowcharts;
timelines; comparison graphics (then/now, A vs B); document and evidence graphics (real documents
only); kinetic typography and callouts. TEXT CARDS ARE THE WEAKEST VISUAL: use them sparingly. The
owner has explicitly asked for fewer text cards and more footage, diagrams, maps, timelines and charts.

Typography: a small consistent system (candidates: Inter, Manrope, IBM Plex, Montserrat, Archivo,
Oswald, Source Serif; all open-licensed, verify each). Defined styles for section titles, headlines,
emphasis, statistics, map labels, chart labels, dates, captions, source credits, subtitles. Animation
must aid comprehension, not decorate. Layout: safe margins, hierarchy, contrast; the same graphics
must adapt to 16:9 and 9:16 (not just crop).

Editing and sound: transitions follow meaning (match cuts, map-zoom, whip, dissolve for emotional
moments, hard cuts for energy). Pacing follows the story (slow before a revelation). Music is not at
constant intensity; silence or a dip at revelations; SFX synced to graphics; narration always clear.

Languages: English now. Hinglish later. Keep a `language` setting in the style config and avoid
hard-coding English assumptions (fonts, Whisper model `base.en`, TTS voices) where it is cheap not to.
Voice: the current TTS voice is temporary and the owner will improve it later. The owner plans to
record their own voice, so `narrate()` must eventually accept a supplied audio file (skip TTS, align
the audio to the script). Do not spend effort on voice quality now.

## 2. Hard constraints

- Hardware: Windows 10, Intel i5-8250U, 7.9 GB RAM, NVIDIA MX110 with 2 GB VRAM. CPU only.
  Local generative image/video models are NOT feasible. Do not add dependencies that need a GPU,
  PyTorch-sized installs or more RAM than this machine has, unless optional and clearly flagged.
  A provider-switch pattern (like `core/llm.py`, `services/tts.py`) is how to leave room for a future
  generator. No Blender. Do not make local AI video generation a requirement.
- Python 3.12.5, PowerShell, venv at `agency/venv`. Run everything from `agency/backend/`.
  Modules run as `python -m tests.test_x` or `python -m tools.audit` (no `.py` suffix).
- Prefer open-source, locally executable tools. Distinguish genuinely open-source software from
  free-but-proprietary services (Pexels/Pixabay footage, Edge TTS, the Gemini API are not open source).
- LLM: Google Gemini via `langchain-google-genai`. The model name comes from `MODEL_NAME` in
  `backend/.env`. The 3.x models have been flaky (503/504/dropped connections); `gemini-2.5-flash` is the
  stable fallback. Free-tier quota is limited: cache everything and avoid redundant model calls.
  Gemini returns `.content` as a list of blocks for some models: always wrap in `text_of(...)`.
- Secrets live in `backend/.env`. Never print, log, commit or paste its contents. (The owner once pasted
  an API key in a screenshot; do not repeat secrets back.)
- A full short currently takes about 9 minutes end to end (about 530 s measured), mostly LLM calls and
  Piper/Kokoro/Whisper on CPU. Test pieces in isolation using the saved files in
  `production/runs/<slug>/` instead of re-running the whole pipeline.

## 3. Integrity rules (non-negotiable)

- Never invent facts, statistics, dates, quotations, documents or screenshots. Every number, date and
  name on screen or in narration must trace to the research sources (`research.json`).
- Evidence/document graphics must come from real files with a recorded source and licence. If a
  required source or dataset is missing, fall back to a different visual; never fake it.
- Distinguish established fact, interpretation and speculation in scripts; hedge simplified analogies.
- Label AI or illustrative reconstructions as such on screen.
- Credit stock footage (Pexels/Pixabay ask for it). Record the licence of every third-party asset.
  Known licences: Natural Earth data is public domain; Fluent Emoji is MIT; Depth Anything V2 Small is
  Apache 2.0 (Base/Large/Giant are CC-BY-NC, do not use); FLUX/Wan are Apache 2.0 but out of scope on
  this hardware; PDF libraries can be copyleft (PyMuPDF is AGPL), check before adding any.
- Map borders: disputed boundaries need a deliberate, documented policy. Ask the owner before building.
- Titles and descriptions must never claim a runtime or content the video does not have.

## 4. Architecture (preserve these names)

Everything is under `backend/`. Pipeline entry: `python run_short.py "topic" [full]` calls
`app.pipeline.short.make_short(topic, style_name=None, preview=True)`.

| Area | Module | Key function(s) |
|---|---|---|
| LLM | `app/core/llm.py` | `get_llm()`, `text_of(message)` |
| Style config | `app/styles.py`, `styles/ref_style.json` | `load_style(name)` (env `STYLE`) |
| Research | `app/agents/fact_research.py` | `build_research(topic)` returns `{topic, queries, warnings, sources[{id,type,title,url,text}], notes}`; raises `ResearchError`. Uses the Wikipedia API directly plus DuckDuckGo and arXiv, an LLM relevance filter, and source-tagged notes |
| Script | `app/agents/style_script.py` | `write_script(topic, research, style, kind="short")`; `kind="long"` raises NotImplementedError (Phase 4) |
| Fact check | `app/agents/verifier.py`, `app/services/factcheck.py` | `verify_script(script, research, max_repairs)` returns `(script, report)`; `sanitize_spec(spec, context, title)`; `numbers_in`, `significant` |
| Direction | `app/agents/director.py`, `producer.py` | `direct(topic, kind, script, pacing)` returns a `Storyboard`; `producer.build(kind, board, shot_list)` builds the scene dict list |
| Voice and timing | `app/agents/voiceover.py`, `app/services/tts.py`, `app/services/align.py` | `narrate(data, out_dir, gap)`, `synthesize(text, wav, gap)`, `scene_bounds`, `caption_words` (strictly increasing starts), `transcribe_words` |
| Footage | `app/agents/scout.py`, `footage.py`, `app/services/stock.py` | `plan_footage(data)`, `fetch_footage(data, plan, out_dir)`, `search_clips`, `download` |
| Graphics design | `app/agents/motion_designer.py` | `design_graphics(scenes)` returns a `MotionPlan` (an LLM picks a template and fills its fields) |
| Motion engine | `app/motion/render.py`, `templates.py`, `theme.py`, `utils.py` | `render_scene(template, params, duration, aspect, out_path, theme, fps, preview)`; `TEMPLATES` registry: title_card, big_number, bullet_reveal, bar_chart, cta_card. Pillow draws frames, piped to FFmpeg. Themes: neon, doc, ref. Short scenes (< 2.2 s) get a faster animation clock |
| Captions | `app/services/captions.py` | `build_ass(words, aspect, style)` (animated word highlight, ASS format; styles shorts, doc, ref) |
| Assembly and sound | `app/agents/assembler.py`, `app/services/sound.py` | `assemble(data, out_path, ass_file, style, preview, polish, profile)`, `credits(data)`, `build_bed` (synthetic music pad plus whooshes, sidechain-ducked, xfade transitions) |
| Packaging | `app/agents/packager.py` | `package(topic, kind, script, duration)`, `render_markdown` |
| Models | `app/graph/video_models.py` | Pydantic: Storyboard/Scene, Shot/ShotList, Packaging, ScoutPlan, MotionSpec/MotionPlan |
| Legacy | `app/graph/builder.py`, `state.py`, `agents/cinematographer.py` | LangGraph blog pipeline and older script graphs. Working; keep. `researcher` in builder.py is the old research node; the short pipeline now uses `fact_research.build_research`. The cinematographer is unused by the short pipeline |

Other folders: `tools/` (analyze_reference, analyze_speech, style_pack, audit, voice_lab; review once
created), `tests/` (ad-hoc scripts run as modules, not a pytest suite), `assets/` (voices, optional
fonts `head.ttf` `body.ttf` `mono.ttf`), `production/` (generated output and cache; gitignore it).
`app/main.py` is empty: there is no FastAPI yet, and no frontend.

Per-run cache: `production/runs/<slug>/` holds research.json, research.md, script.txt, claims.json,
storyboard.json, timed.json (voice and timing), audio/voice.wav + words.json, scout.json, clips/,
graphics.json, visual_guard.json, captions.ass, video/preview.mp4|final.mp4, packaging_base.md,
packaging.md, scenes.json. Each pipeline step is skipped if its file exists, so delete a file to redo that
step (and the steps after it). The voice cache is invalidated by a `tts_tag` when voice settings change.
When the fact-check repairs a script, the pipeline deletes the dependent caches itself.

Technical facts worth knowing:
- Whisper timing: `faster-whisper` is fed audio decoded by the bundled FFmpeg (`_load_audio`), because
  its normal path crashes with the installed PyAV (19.x). Default model `base.en` (English only).
- FFmpeg comes from `imageio_ffmpeg`. Verified filters: xfade, sidechaincompress, loudnorm, ass, zoompan,
  gblur, overlay. Windows paths inside filter strings are escaped by `_filter_path`.
- TTS engines: `piper` | `kokoro` | `edge`, chosen by `TTS_ENGINE`. Kokoro model files live in
  `assets/voices/kokoro/`. The pipeline speaks sentence by sentence with a configurable pause.
- Transient API errors (503, 504, 429, timeouts) are retried by `attempt()` in `pipeline/short.py`;
  real bugs are not retried.
- `Ctx` (motion/utils.py) scales sizes by `u`, so templates render at half-size previews too.
- Web search (DuckDuckGo via `ddgs`) often times out or returns nothing; Wikipedia is the reliable source.

## 5. Conventions

- Small functions, type hints, plain Python. Structured LLM output via Pydantic models; all fields
  required (no defaults) so the model fills them. Cache expensive outputs to JSON.
- New capabilities go in new modules/templates registered in existing registries (`TEMPLATES`, style
  JSON, provider switches), not in rewrites of working files.
- Every visual feature must work for both 9:16 and 16:9 and for both `short` and `long`. Take `aspect`
  and `kind` as parameters; use relative layout (the `u` unit and fractions), never hard-coded pixels.
- Never trust the LLM for arithmetic, timing or numbers: compute in code and verify with code.
- Avoid silent failure: print what was skipped and why (search failures, dropped items, fixed specs).
- Add a test script in `tests/` for each feature that runs without model calls where possible.
- Give whole-file replacements when a change touches several places; partial patches caused bugs before
  (a recursion bug from a bad paste in `short.py`, a stale function signature in `voiceover.py`).

## 6. How to work with the owner

- The owner is learning. Explain what you change and why, briefly and in plain language.
- Work phase by phase (see STATUS.md). Before each phase, state the file-level plan and wait for
  approval. Do not start the next phase until the owner has reviewed real rendered videos from the
  current one and approved.
- After each phase, run the review tooling, tell the owner exactly what to watch for, and ask for their
  verdict. Be honest about what is untested: never claim a feature works unless you ran it. You cannot
  watch video: say so, and rely on reports, contact sheets and the owner's description.
- Prefer targeted edits. Keep existing function names and signatures. If a signature must change, keep
  backward compatibility (new optional parameters with defaults).
- Be economical with LLM calls and with the owner's tokens: short answers, no recaps of the obvious.
- Commit often to git, one commit per working step.

## 7. Common commands (from `backend/`)

```
python run_short.py "topic"            # preview (half-size) render, cached per step
python run_short.py "topic" full       # full-size render
python -m tools.audit                  # environment and code inventory -> production/audit_report.txt
python -m tools.review <slug>          # review report and contact sheet (create tools/review.py first)
python -m tests.test_research "topic"  # research only
python -m tests.test_templates         # render the motion templates (no model calls)
python -m tools.style_pack "video.mp4" name   # measure a reference video for style
```

Environment variable names (values are secret, never print them): GOOGLE_API_KEY, MODEL_NAME,
PIXABAY_API_KEY or PEXELS_API_KEY (optional STOCK_PROVIDER), TTS_ENGINE, KOKORO_VOICE, KOKORO_SPEED,
PIPER_VOICE, WHISPER_MODEL, STYLE.
