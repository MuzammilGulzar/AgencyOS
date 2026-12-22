# Faceless Video Engine

A topic goes in. A researched, fact-checked, narrated, captioned video plus its packaging comes out.

Shorts (9:16, 30 to 90 seconds) come first. Long-form (16:9, 8 to 40 minutes) is designed for but not built yet.

> **Status: work in progress.** The pipeline runs end to end and passes its technical checks, but the visual quality is not yet good enough to publish. See [Known problems](#known-problems) and `STATUS.md`.

## What it does

```
topic
  -> research            sources, kept and ranked
  -> script              hook, curiosity, context, revelation, payoff, ending
  -> fact check          every claim, statistic and date checked against the sources
  -> director            storyboard: scenes, moods, locations
  -> voiceover + timing  the real voice timing is the clock for everything after
  -> cut to sentences    scenes become small "pieces", one per sentence
  -> beat planner        what each piece explains
  -> video plan          one request plans every picture before anything is made (video_plan.md)
  -> footage             only where the plan asks for it, capped
  -> real images         openly licensed pictures for concrete nouns
  -> graphics            badges, diagrams, timelines, chat, panel, checklist, charts
  -> cue sync            each picture appears when the narrator says its word
  -> quality gate
  -> render gate         blocks the render if any moment has no picture
  -> assemble            video, captions, music under the voice
  -> post-render QC      duration, size, fps, codecs, black and frozen frames, silence, clipping
  -> packaging           title, description, thumbnail, attribution, deliverables.json
```

Every stage caches its result in `production/runs/<topic>/`. Delete a stage's file to redo that stage.

## Requirements

- Windows 10 or later (also works on Linux and macOS)
- Python 3.12
- `ffmpeg` and `ffprobe` on the PATH
- API keys (see below). Free tiers work, but have daily limits.

Tested on an i5-8250U with 8 GB RAM and no GPU. There is no GPU, torch or Blender requirement.

## Setup

```powershell
cd backend
python -m venv ..\venv
..\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env        # then fill in your keys
python tools\check_install.py
```

`check_install.py` compares your files with the expected versions and lists any that differ.

### Keys (`backend/.env`)

```
MODEL_NAME=
MODEL_FALLBACK=
GOOGLE_API_KEY=
GROQ_API_KEY=
GROQ_MODEL=
PEXELS_API_KEY=
PIXABAY_API_KEY=
```

**Never commit `.env` or paste it anywhere.** It is in `.gitignore`. Before sharing any log or file, check it for keys.

## Running

From `backend`:

```powershell
python run_shorts.py "how do we remember things?"
```

Plan only (writes `video_plan.md` and stops, so you can read it before anything is drawn):

```powershell
$env:PLAN_ONLY=1
python run_shorts.py "how do we remember things?"
Remove-Item Env:PLAN_ONLY      # turn it off again
```

Review the result:

```powershell
python tools\review.py "how do we remember things?"
```

Output is in `production/runs/<topic>/`:

| File | What it is |
|---|---|
| `video/preview.mp4` or `video/final.mp4` | the video |
| `captions.ass` | subtitles |
| `video_plan.md` / `video_plan.json` | the plan; edit the JSON to change a picture |
| `thumbnail.png` | thumbnail |
| `packaging.md` | title, description, credits |
| `attribution.json`, `images.json` | licences and credits for images and stock clips |
| `qc.json`, `coverage.json` | technical checks |
| `deliverables.json` | what is ready; `ready_to_upload` is true only if QC passed and it is not a preview |
| `review_sheet.png` | contact sheet of the finished video |

### Useful switches

| Setting | Effect |
|---|---|
| `PLAN_ONLY=1` | stop after writing the plan |
| `VIDEO_PLAN=0` | use the older per-piece stages instead of the plan |
| `REAL_IMAGES=0` | do not fetch real images; use drawn icons |
| `GENERATE_CLIPS=1` | allow up to 2 AI-generated clips (Google video model; needs billing; carries a SynthID mark, so disclose it on YouTube) |
| `styles/ref_style.json` | look, pacing, footage share, sound, captions, quality limits |

## Project layout

```
backend/
  run_shorts.py          entry point
  app/
    agents/              script, director, beats, video planner, assembler
    core/llm.py          the only text-model caller (cache, fallback, request cap)
    graph/               data models
    motion/              templates, icons, renderer, backgrounds
    pipeline/short.py    the stage order
    services/            footage, images, cues, quality gate, QC, sound, deliver
  styles/ref_style.json  the style file
  tools/                 check_install, review, ref_sheet (study kit for reference videos)
  tests/                 offline tests
```

## Tests

Offline, no network or keys needed:

```powershell
python -m tests.test_plan
python -m tests.test_build
python -m tests.test_timeline
python -m tests.test_images
python -m tests.test_deliver
python -m tests.test_flow
python -m tests.test_cues
python -m tests.test_fit
```

## Rules the engine follows

- Facts, statistics and dates are checked before the video is made.
- Every picture is planned from what the sentence explains; footage is need-based and capped.
- Graphics appear on screen when the narrator says the related word.
- No empty or black frame: the render gate blocks the render if any moment has no picture.
- Real images only from openly licensed sources (public domain, CC0, CC BY, CC BY-SA), with credit saved. A named person is shown only if an openly licensed portrait exists.
- Reference videos are studied for structure and pace only. Nothing from another channel's pictures, words, handle or branding is copied.
- One narrator voice for now; English only. Hinglish and the owner's own voice come later (the `language` setting is kept for that).

## Known problems

Honest list, from the latest review of a real render:

- The opening is not a real hook: the script opens with a textbook sentence and the first scene is plain footage.
- Graphics fill only the top half of the frame.
- Two layouts repeat across most scenes, so it feels like a slideshow.
- Many icons are generic metaphors that do not explain the narration.
- Footage is not checked against the sentence and can contradict it.
- Real-image searches can match the wrong thing; their relevance is not verified.
- The quality gate measures technical shape, not whether a viewer would keep watching.

Next steps are in `STATUS.md`: a hook stage, full-frame layouts, persistent animated explainers (brain, neurons, curves, timelines), footage and image relevance checks, and a gate that checks what a viewer sees.

## Not built yet

Animated maps, archival material handling, a documentary look chosen per topic, kinetic word captions, automatic re-render after a failed QC, long-form, Hinglish, the owner's own voice.

## Licence and credits

Add your licence here. Stock footage and images carry their own licences; credits are written to `packaging.md` and `attribution.json` for every run.