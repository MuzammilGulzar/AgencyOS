# Project status and roadmap

Last updated: 2026-12-07. Update this file at the end of every work session.

## Where we are

Shorts pipeline works end to end (topic -> research -> script -> fact check -> storyboard -> voice
and timing -> footage or graphics -> captions -> assembled MP4 -> packaging). It has been run on
several topics, most recently "What is random forest and how does it work?" (528 s, 16 scenes, 62.5 s).
Long-form, maps, charts beyond a basic bar chart, timelines, evidence graphics, the API and the
frontend do not exist yet.

### Phase 0: fix what exists (DELIVERED, owner reports the script now looks good)
Built: Wikipedia-API research with LLM query planning, relevance filtering and a `research.json` source
ledger (fails loudly when nothing relevant is found); a claim-by-claim fact checker with one automatic
repair pass and a code check that overrides the model on numbers; a number guard (`sanitize_spec`)
that strips any on-screen number the narration does not contain; script prompts with varied sentence
length and hedging; packaging that cannot state a wrong runtime; a caption-overlap fix; retries and
per-step caching in `pipeline/short.py`.

Verified from the owner's last run: research kept 5 encyclopedia sources; fact check found 14 supported
and 1 partly supported, 0 flagged; the number guard fixed 1 item; caption build ran.

Known gaps and bugs to fix next (small):
1. `tools/review.py` was provided in chat but the owner's run shows `No module named tools.review`: it
   is probably not saved. Recreate it. (`app/tools/preview.py` exists and crashes with
   `data["scenes"]` on None; it is a stray file, inspect it and either fix or delete.)
2. The fact checker leaves "partly_supported" claims in the script. The final script still says
   "far better performance than one model alone" although the source only supports "better". Make
   `is_bad` treat partly_supported comparison/statistic claims as repairable, or run the repair on
   them. Add a regression test with this exact case.
3. DuckDuckGo web search timed out or returned nothing in the last run (startpage/mojeek timeouts).
   Research still worked through Wikipedia. Keep the loud warnings; consider a timeout and fewer
   retries so it does not cost minutes (research took about 180 s).
4. Visual quality is the real problem: in the last run 11 of 13 designed scenes were title_card or
   bullet_reveal text cards and only 2 scenes got stock footage. That is the baseline Phase 1-2 must beat.
5. The assembler log in the last run did not list scenes 6, 8 and 10. Check whether that was only a
   copy-paste gap or real missing segments.
6. `app/main.py` is empty; `tests/text1.py` and `app/tools/voice_lab.py` are stray (move or delete).

## Owner's adjustments to the plan (binding)

- The beat planner must understand what each part of the narration is trying to EXPLAIN and choose
  visuals by that purpose, not just split the script into scenes. It should carry the claims and
  sources each beat illustrates.
- Factual claims, statistics and dates must be verified (Phase 0 foundations exist; extend them).
- Design for Shorts AND long-form documentaries from the beginning. No redesign later.
- Prefer cinematic footage, animated diagrams, maps, timelines and charts over text cards.
- Review the actual rendered videos after each phase before moving on.
- Keep existing architecture and function names. No Blender, no local AI video generation requirement.
- Keep the current voice for now; the owner will record their own voice later.
- Work phase by phase, with approval before each phase.

## Roadmap

**Phase 1: foundation (next, awaiting owner approval of the file-level plan)**
- Beat planner: a new agent between `direct()` and the visual designers. For each beat it records the
  narrative role (establish place, introduce concept, explain process, show statistic, show comparison,
  show timeline, present evidence, emotional impact, transition), the claims and source ids it
  illustrates, the data it needs, and the preferred visual with a fallback. Output is a Pydantic model
  cached as `beats.json`.
- Visual registry: extend `TEMPLATES` with a capability record per visual (aspects supported, inputs
  required, needs data or assets, fallback). Choose from it by beat role; enforce variety rules
  (for example limit text cards to a small share and never repeat the same visual twice in a row).
- Typography tokens (the 10 text styles) and orientation-aware safe zones, so templates work in 9:16
  and 16:9.
- Script format that carries visual opportunities and labels fact vs interpretation vs speculation.
- `language` setting in the style config. Test: three sample scripts produce readable beat plans before
  any rendering.

**Phase 2: procedural diagrams and data graphics.** A persistent animated neural-network/process
diagram that evolves across scenes (replaces the text cards in the neural-network video); flowcharts,
line/area/donut charts, comparisons, timelines; every data graphic requires sourced data.

**Phase 3: footage quality.** Relevance ranking of stock clips (Pixabay returns tags: use them first,
no ML), landscape-clip handling instead of blind center-crop, depth-based parallax on stills (Depth
Anything V2 Small, Apache 2.0, optional and CPU-only), automatic "illustrative reconstruction" labels.

**Phase 4: long-form and evidence.** `write_script(kind="long")` with the documentary arc, section
by section generation with per-section fact checking, chunked rendering and chunked music (the current
music generator allocates full-length arrays and would run out of RAM at 40 minutes), animated maps
(Natural Earth, public domain; agree a disputed-border policy first), document/evidence template using
real files only.

**Phase 5: sync and sound.** Cue-based animation tied to word timestamps, the director's per-scene
sound notes mapped to a small library of synthesized SFX, ambience, music dips at revelations,
transition choice by beat role.

**Later (not now):** Hinglish (needs a multilingual Whisper model, Hindi-capable TTS or the owner's own
voice, a Devanagari font); the owner's own recorded voice (`narrate()` accepts an audio file); voice
quality; FastAPI backend and a frontend with background jobs; image-to-video only if hardware changes.

## Review protocol after each phase
1. Run a full short (and from Phase 4, a long-form sample) on a topic the owner picks.
2. Run `python -m tools.review <slug>` and attach `review_sheet.png`, plus the new JSON artifacts.
3. State exactly what the owner should watch for; ask for their verdict before starting the next phase.
