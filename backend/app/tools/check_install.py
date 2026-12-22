"""Tells you which files on THIS computer differ from the versions Claude last sent.

Run from the backend folder:   python tools/check_install.py
STALE    = your copy differs (an older version, or you edited it yourself). Send the list to Claude.
MISSING  = the file is not there.
Line endings and blank lines are ignored, so a Windows copy still compares equal.
"""
import hashlib
from pathlib import Path

EXPECTED = {
    "app/agents/assembler.py": "b9333275e0ae",
    "app/agents/beat_planner.py": "640200475bc0",
    "app/agents/fact_research.py": "9e8b327f30be",
    "app/agents/footage.py": "d6788735d042",
    "app/agents/motion_designer.py": "ab29257b52c0",
    "app/agents/pacing.py": "b2c06f0c1bdc",
    "app/agents/scout.py": "585a86cbe7ad",
    "app/agents/style_script.py": "5a206d9363d7",
    "app/agents/verifier.py": "23f841263557",
    "app/core/llm.py": "87b2948275b3",
    "app/graph/video_models.py": "98a930603aca",
    "app/motion/icons.py": "7a6f81849bee",
    "app/motion/registry.py": "8227aaff565f",
    "app/motion/render.py": "bf6f3ebad1d4",
    "app/motion/templates.py": "9fcd29478306",
    "app/motion/theme.py": "36316e557311",
    "app/motion/utils.py": "e76eacdb92fd",
    "app/pipeline/short.py": "00bd26b2435b",
    "app/services/captions.py": "182f5c8f0733",
    "app/services/cues.py": "17fc13d97d0d",
    "app/services/datacheck.py": "490e759c896c",
    "app/services/fit.py": "77418bfefce1",
    "app/services/flow.py": "18577a84cef4",
    "app/services/scriptcheck.py": "5386bee484ff",
    "app/services/scriptsheet.py": "6daa3b931d9a",
    "app/services/sound.py": "ec4970a1f3ca",
    "app/services/split.py": "e4bb94b5e5fe",
    "app/services/stock.py": "29af11aae889",
    "ref_style.json": "368db9b1f9ab",
    "tools/review.py": "b40aff350c96",
}


def norm(text: str) -> str:
    return "\n".join(l.rstrip() for l in text.replace("\r", "").split("\n") if l.strip())


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    stale = []
    for name, want in EXPECTED.items():
        p = root / name
        if not p.exists():
            print(f"MISSING  {name}")
            stale.append(name)
            continue
        got = hashlib.sha256(norm(p.read_text(encoding="utf-8", errors="replace")).encode()).hexdigest()[:12]
        if got != want:
            print(f"STALE    {name}")
            stale.append(name)
    print()
    print("All files match." if not stale else f"{len(stale)} file(s) differ: send this list to Claude.")


if __name__ == "__main__":
    main()