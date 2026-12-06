# import json
# import re
# from pathlib import Path


# def norm(t: str) -> str:
#     t = re.sub(r"\[[^\]]*\]", "", t)  # drop [VISUAL: ...] and [ON-SCREEN TEXT: ...] cues
#     t = re.sub(r"[*#_]", "", t)       # drop Markdown symbols
#     t = t.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')  # curly quotes
#     return re.sub(r"\s+", " ", t).strip().lower()


# script = norm(Path("short_script.md").read_text(encoding="utf-8"))
# scenes = json.loads(Path("production/short.json").read_text(encoding="utf-8"))["scenes"]

# for s in scenes:
#     print(s["number"], "OK" if norm(s["narration"]) in script else "MISMATCH")

# print("script words:", len(script.split()))
# print("narration words:", sum(len(s["narration"].split()) for s in scenes))

import difflib
import json
import re
from pathlib import Path


def norm(t: str) -> str:
    t = re.sub(r"\[[^\]]*\]", "", t)
    t = re.sub(r"[*#_]", "", t)
    t = t.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    t = t.replace("\u2014", " ")  # treat em dashes as spaces
    return re.sub(r"\s+", " ", t).strip().lower()


script = norm(Path("short_script.md").read_text(encoding="utf-8")).split()
scenes = json.loads(Path("production/short.json").read_text(encoding="utf-8"))["scenes"]
spoken = norm(" ".join(s["narration"] for s in scenes)).split()

print("scenes:", len(scenes), "| numbers:", [s["number"] for s in scenes])
print("script words:", len(script), "| narration words:", len(spoken))

if script == spoken:
    print("PERFECT MATCH: every word, in order, exactly once")
else:
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, script, spoken).get_opcodes():
        if op != "equal":
            print(op.upper(), "| script:", " ".join(script[a1:a2]), "| narration:", " ".join(spoken[b1:b2]))