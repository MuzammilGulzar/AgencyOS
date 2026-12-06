import json
import os
from pathlib import Path

STYLE_DIR = Path(__file__).resolve().parents[1] / "styles"


def load_style(name: str | None = None) -> dict:
    name = name or os.getenv("STYLE", "ref_style")
    return json.loads((STYLE_DIR / f"{name}.json").read_text(encoding="utf-8"))