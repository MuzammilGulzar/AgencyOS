import sys
import time
import wave
from pathlib import Path

import numpy as np
import requests

from app.services import tts

OUT = Path("production/voice_lab")
KOKORO_DIR = Path("assets/voices/kokoro")
KOKORO_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"

CANDIDATES = {
    "kokoro": ["af_heart", "af_bella", "af_nicole", "am_adam", "am_michael", "bm_george"],
    "piper": ["en_US-ryan-high", "en_US-lessac-high", "en_US-amy-medium", "en_GB-alan-medium"],
    "edge": ["en-US-AndrewNeural", "en-US-BrianNeural", "en-US-AvaNeural", "en-GB-RyanNeural"],
}


def sample_text() -> str:
    files = sorted(Path("production/runs").glob("*/script.txt"), key=lambda p: p.stat().st_mtime)
    if not files:
        return ("Dreams feel random. They are not. Your brain replays the day, sorts what matters, "
                "and throws the rest away.")
    text = " ".join(files[-1].read_text(encoding="utf-8").split()[:45])
    cut = max(text.rfind("."), text.rfind("!"), text.rfind("?"))
    return text[: cut + 1] if cut > 20 else text


def normalize(path: Path, peak: float = 0.89) -> float:
    with wave.open(str(path)) as f:
        params, raw = f.getparams(), f.readframes(f.getnframes())
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64)
    x *= peak * 32767 / (np.max(np.abs(x)) or 1)
    with wave.open(str(path), "wb") as f:
        f.setparams(params)
        f.writeframes(x.astype(np.int16).tobytes())
    return tts.wav_seconds(path)


def _download(name: str) -> Path:
    KOKORO_DIR.mkdir(parents=True, exist_ok=True)
    target = KOKORO_DIR / name
    if target.exists():
        return target
    print(f"  downloading {name} (one time, may take a few minutes)...", flush=True)
    tmp = target.with_suffix(target.suffix + ".part")
    with requests.get(KOKORO_BASE + name, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1024 * 512):
                f.write(chunk)
    tmp.replace(target)
    return target


_kokoro = None


def speak_kokoro(text: str, voice: str, path: Path) -> None:
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(str(_download("kokoro-v1.0.onnx")), str(_download("voices-v1.0.bin")))
    samples, rate = _kokoro.create(text, voice=voice, speed=1.0, lang="en-us")
    pcm = (np.clip(samples, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(pcm.tobytes())


def speak_piper(text: str, voice: str, path: Path) -> None:
    tts.PIPER_VOICE = voice
    tts._piper(text, path)


def speak_edge(text: str, voice: str, path: Path) -> None:
    tts.EDGE_VOICE = voice
    tts._edge(text, path)


SPEAKERS = {"kokoro": speak_kokoro, "piper": speak_piper, "edge": speak_edge}


def main() -> None:
    args = sys.argv[1:]
    engines = [a for a in args if a in SPEAKERS] or ["kokoro", "piper"]
    text = " ".join(a for a in args if a not in SPEAKERS) or sample_text()
    OUT.mkdir(parents=True, exist_ok=True)
    print("Sample text:", text, "\n")

    rows = []
    for engine in engines:
        for voice in CANDIDATES[engine]:
            path = OUT / f"{engine}__{voice}.wav"
            start = time.time()
            try:
                SPEAKERS[engine](text, voice, path)
                length = normalize(path)
                rows.append((engine, voice, f"{length:.1f}s audio", f"{time.time() - start:.1f}s to make"))
            except Exception as e:
                rows.append((engine, voice, "FAILED", str(e).strip().splitlines()[-1][:90] if str(e).strip() else "?"))
            print("  ", *rows[-1], flush=True)

    print(f"\nFiles are in {OUT}. Listen to each and note your top 2-3.")


if __name__ == "__main__":
    main()