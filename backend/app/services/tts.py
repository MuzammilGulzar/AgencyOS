import os
import shutil
import subprocess
import sys
import wave
import requests
from pathlib import Path
import re
import numpy as np
import imageio_ffmpeg
from dotenv import load_dotenv

load_dotenv()

ENGINE = os.getenv("TTS_ENGINE", "piper").lower()  # "piper" or "edge"
PIPER_VOICE = os.getenv("PIPER_VOICE", "en_US-lessac-medium")
EDGE_VOICE = os.getenv("EDGE_VOICE", "en-US-AriaNeural")
VOICE_DIR = Path(__file__).resolve().parents[2] / "assets" / "voices"


def _run(cmd: list[str], text: str | None = None) -> None:
    r = subprocess.run(cmd, input=text.encode("utf-8") if text else None, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "ignore")[-600:])


def _ensure_voice() -> Path:
    """Download the voice files once, then reuse them."""
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    model = VOICE_DIR / f"{PIPER_VOICE}.onnx"
    config = VOICE_DIR / f"{PIPER_VOICE}.onnx.json"
    if model.exists() and config.exists():
        return model

    locale, name, quality = PIPER_VOICE.split("-")  # e.g. en_US, lessac, medium
    lang = locale.split("_")[0]
    base = (
        "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/"
        f"{lang}/{locale}/{name}/{quality}/{PIPER_VOICE}"
    )
    for suffix, target in ((".onnx", model), (".onnx.json", config)):
        tmp = target.with_suffix(target.suffix + ".part")
        with requests.get(base + suffix, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(1024 * 256):
                    f.write(chunk)
        tmp.replace(target)
    return model


def _piper(text: str, out_wav: Path) -> None:
    model = _ensure_voice()
    exe = shutil.which("piper")
    base = [exe] if exe else [sys.executable, "-m", "piper"]
    _run(base + ["--model", str(model), "--output_file", str(out_wav)], text)

def _edge(text: str, out_wav: Path) -> None:
    mp3 = out_wav.with_suffix(".mp3")
    _run([sys.executable, "-m", "edge_tts", "--voice", EDGE_VOICE, "--text", text,
          "--write-media", str(mp3)])
    _run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(mp3), str(out_wav)])


def wav_seconds(path: Path) -> float:
    with wave.open(str(path)) as f:
        return f.getnframes() / f.getframerate()


# def synthesize(text: str, out_wav: Path) -> float:
#     """Speak `text` into a WAV file and return its length in seconds."""
#     out_wav.parent.mkdir(parents=True, exist_ok=True)
#     (_edge if ENGINE == "edge" else _piper)(text, out_wav)
#     return wav_seconds(out_wav)

_KOKORO = None
KOKORO_VOICE = os.getenv("KOKORO_VOICE", "af_heart")
KOKORO_SPEED = float(os.getenv("KOKORO_SPEED", "1.0"))


def _kokoro(text: str, out_wav: Path) -> None:
    global _KOKORO
    if _KOKORO is None:  # loaded once, reused for every sentence
        from kokoro_onnx import Kokoro

        d = VOICE_DIR / "kokoro"
        _KOKORO = Kokoro(str(d / "kokoro-v1.0.onnx"), str(d / "voices-v1.0.bin"))
    samples, rate = _KOKORO.create(text, voice=KOKORO_VOICE, speed=KOKORO_SPEED, lang="en-us")
    pcm = (np.clip(samples, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(pcm.tobytes())

def _speak(text: str, out_wav: Path) -> None:
    {"edge": _edge, "kokoro": _kokoro}.get(ENGINE, _piper)(text, out_wav)

def synthesize(text: str, out_wav: Path, gap: float = 0.0) -> float:
    """Speak `text` into a WAV file and return its length. gap = seconds of silence between sentences."""
    if ENGINE == "kokoro":
        gap = max(gap, 0.2)  # speak sentence by sentence; one long call may exceed the model's text limit
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    if gap <= 0 or len(sentences) < 2:
        _speak(text, out_wav)
        return wav_seconds(out_wav)

    parts = []
    for i, sentence in enumerate(sentences):
        part = out_wav.with_name(f"{out_wav.stem}_part{i}.wav")
        _speak(sentence, part)
        parts.append(part)

    with wave.open(str(parts[0])) as f:
        params = f.getparams()
    silence = b"\x00" * (int(gap * params.framerate) * params.sampwidth * params.nchannels)
    with wave.open(str(out_wav), "wb") as out:
        out.setparams(params)
        for i, part in enumerate(parts):
            with wave.open(str(part)) as f:
                out.writeframes(f.readframes(f.getnframes()))
            if i < len(parts) - 1:
                out.writeframes(silence)
    for part in parts:
        part.unlink()
    return wav_seconds(out_wav)