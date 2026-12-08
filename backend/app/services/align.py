import difflib
import os
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np

WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base.en")


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def _load_audio(wav: Path):
    """Decode an audio file to 16 kHz mono float samples with the bundled FFmpeg (no PyAV)."""
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-i", str(wav),
           "-f", "f32le", "-ac", "1", "-ar", "16000", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def transcribe_words(wav: Path) -> list[dict]:
    from faster_whisper import WhisperModel

    model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(_load_audio(wav), word_timestamps=True, language="en")
    return [
        {"word": w.word.strip(), "start": w.start, "end": w.end}
        for seg in segments
        for w in seg.words
    ]


def _align(scenes: list[dict], words: list[dict], audio_len: float):
    """Match script words to Whisper's words. Returns (owner_scene, start, end) per script token."""
    script, owner = [], []
    for i, s in enumerate(scenes):
        for tok in _tokens(s["narration"]):
            script.append(tok)
            owner.append(i)

    heard, h_start, h_end = [], [], []
    for w in words:
        for tok in _tokens(w["word"]):
            heard.append(tok)
            h_start.append(w["start"])
            h_end.append(w["end"])

    n = len(script)
    start, end = [None] * n, [None] * n
    matcher = difflib.SequenceMatcher(None, script, heard, autojunk=False)
    for a, b, size in matcher.get_matching_blocks():
        for k in range(size):
            start[a + k], end[a + k] = h_start[b + k], h_end[b + k]

    # Words Whisper heard differently (e.g. "19" for "nineteen"): spread them between neighbours.
    i = 0
    while i < n:
        if start[i] is not None:
            i += 1
            continue
        j = i
        while j < n and start[j] is None:
            j += 1
        lo = end[i - 1] if i > 0 else 0.0
        hi = start[j] if j < n else audio_len
        step = (hi - lo) / (j - i)
        for k in range(i, j):
            start[k], end[k] = lo + (k - i) * step, lo + (k - i + 1) * step
        i = j
    return owner, start, end


def scene_bounds(scenes: list[dict], words: list[dict], audio_len: float, tail: float = 0.6) -> list[float]:
    """Return len(scenes)+1 boundary times. Scene i runs from bounds[i] to bounds[i+1]."""
    owner, start, end = _align(scenes, words, audio_len)
    first, last = {}, {}
    for idx, sc in enumerate(owner):
        first.setdefault(sc, start[idx])
        last[sc] = end[idx]

    bounds = [0.0]
    for i in range(1, len(scenes)):
        prev_end = last.get(i - 1, bounds[-1])
        next_start = first.get(i, prev_end)
        bounds.append(max((prev_end + next_start) / 2, bounds[-1] + 0.1))
    bounds.append(max(audio_len + tail, bounds[-1] + 0.1))
    return bounds

def caption_words(scenes: list[dict], words: list[dict], audio_len: float) -> list[dict]:
    """Every spoken word as it should appear on screen: {text, start, end, scene}.
    Text comes from the script, not from Whisper, so a misheard word never reaches a caption.
    Start times are forced to increase, so caption events never overlap."""
    _, start, end = _align(scenes, words, audio_len)
    out, k, prev = [], 0, -1.0
    for i, s in enumerate(scenes):
        for display in s["narration"].replace("\u2014", " \u2014 ").split():
            n = len(_tokens(display))
            if n == 0:  # a lone dash
                continue
            st = max(start[k], prev + 0.07)
            en = max(end[k + n - 1], st + 0.07)
            out.append({"text": display, "start": st, "end": en, "scene": i})
            prev = st
            k += n
    return out