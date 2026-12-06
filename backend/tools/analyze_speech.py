import statistics
import sys
from pathlib import Path

from app.services.align import transcribe_words


def main(path: str) -> None:
    words = transcribe_words(Path(path))
    if not words:
        print("No speech found")
        return
    span = words[-1]["end"] - words[0]["start"]
    gaps = [b["start"] - a["end"] for a, b in zip(words, words[1:])]
    pauses = [g for g in gaps if g > 0.35]

    sentences, n = [], 0
    for w in words:
        n += 1
        if w["word"][-1:] in ".?!":
            sentences.append(n)
            n = 0
    if n:
        sentences.append(n)

    print(f"Words: {len(words)} | speaking time: {span:.1f}s")
    print(f"Speech rate: {len(words) / span * 60:.0f} words/min ({len(words) / span:.2f} words/sec)")
    print(f"First word starts at: {words[0]['start']:.2f}s | words in first 3s: "
          f"{sum(1 for w in words if w['start'] < 3)}")
    print(f"Sentences: {len(sentences)} | avg {statistics.mean(sentences):.1f} words, "
          f"longest {max(sentences)}")
    print(f"Pauses over 0.35s: {len(pauses)} | avg {statistics.mean(pauses) if pauses else 0:.2f}s, "
          f"longest {max(pauses) if pauses else 0:.2f}s")


if __name__ == "__main__":
    main(sys.argv[1])