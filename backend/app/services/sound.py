import subprocess
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np

SR = 48000
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
MUSIC_DIR = Path(__file__).resolve().parents[2] / "assets" / "music"

CHORDS = [  # Am, F, C, G: a gentle loop that stays out of the way
    [110.00, 220.00, 261.63, 329.63],
    [87.31, 174.61, 220.00, 261.63],
    [130.81, 196.00, 261.63, 329.63],
    [98.00, 196.00, 246.94, 293.66],
]


def synth_pad(duration: float) -> np.ndarray:
    n = int(duration * SR)
    t = np.arange(n) / SR
    seg, out, k = 8.0, np.zeros(n), 0
    while k * seg < duration + 1:
        start, end = k * seg, (k + 1) * seg
        w = np.clip((t - (start - 1.5)) / 1.5, 0, 1) * np.clip(((end + 1.5) - t) / 1.5, 0, 1)
        w = np.sin(w * np.pi / 2) ** 2
        tone = np.zeros(n)
        for f in CHORDS[k % len(CHORDS)]:
            for detune in (-0.35, 0.35):
                tone += np.sin(2 * np.pi * (f + detune) * t)
        out += tone * w
        k += 1
    out *= 0.8 + 0.2 * np.sin(2 * np.pi * 0.12 * t)  # slow swell
    return out / (np.max(np.abs(out)) or 1) * 0.5


def make_whoosh(length: float = 0.5) -> np.ndarray:
    n = int(length * SR)
    noise = np.random.default_rng(7).standard_normal(n)
    a = 1 - np.exp(-2 * np.pi * np.geomspace(250, 7000, n) / SR)  # low-pass opens up: the "sweep"
    y, prev = np.empty(n), 0.0
    for i in range(n):
        prev += a[i] * (noise[i] - prev)
        y[i] = prev
    x = np.linspace(0, 1, n)
    y *= np.where(x < 0.6, (x / 0.6) ** 2, ((1 - x) / 0.4) ** 2)
    return y / (np.max(np.abs(y)) or 1)


def _decode(path: Path) -> np.ndarray:
    cmd = [FFMPEG, "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def load_music(duration: float) -> np.ndarray:
    n = int(duration * SR)
    files = sorted(p for p in MUSIC_DIR.glob("*") if p.suffix.lower() in {".mp3", ".wav", ".m4a", ".ogg", ".flac"}) \
        if MUSIC_DIR.exists() else []
    if not files:
        return synth_pad(duration)
    x = _decode(files[0])
    x = np.tile(x, int(np.ceil(n / len(x))))[:n]
    return x / (np.max(np.abs(x)) or 1) * 0.5


def build_bed(out_path: Path, duration: float, cut_times: list[float],
              music_gain: float = 0.35, sfx_gain: float = 0.25, sfx_every: int = 2) -> Path:
    """Music plus whooshes on the cuts, as one mono WAV. The assembler ducks it under the voice."""
    n = int(duration * SR)
    bed = np.zeros(n)
    music = load_music(duration)[:n]
    bed[: len(music)] = music * music_gain

    whoosh = make_whoosh()
    for i, t in enumerate(cut_times):
        start = int((t - 0.3) * SR)  # the whoosh peaks right on the cut
        if i % sfx_every == 0 and start >= 0 and start + len(whoosh) <= n:
            bed[start : start + len(whoosh)] += whoosh * sfx_gain

    out_path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(bed, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(out_path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(pcm.tobytes())
    return out_path