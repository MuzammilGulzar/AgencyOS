import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import imageio_ffmpeg

TEXT_CARDS = {"title_card", "bullet_reveal", "cta_card", "hook_cards"}


def secs(t: str) -> float:
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def load(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def main(slug: str) -> None:
    run = Path("production/runs") / slug
    data = load(run / "scenes.json")
    scenes = data["scenes"]
    out = [f"REVIEW: {slug}", f"Runtime {data['total_sec']}s | {len(scenes)} scenes | "
           f"avg {data['total_sec'] / len(scenes):.1f}s | longest {max(s['duration_sec'] for s in scenes):.1f}s"]

    kinds = Counter()
    for s in scenes:
        spec = (s.get("graphic") or {}).get("spec") or {}
        kinds["stock footage" if s.get("clip") else spec.get("template", "fallback")] += 1
    cards = sum(v for k, v in kinds.items() if k in TEXT_CARDS)
    out += ["", "VISUAL MIX: " + ", ".join(f"{k} {v}" for k, v in kinds.most_common()),
            f"Text-card share: {cards}/{len(scenes)} ({100 * cards // len(scenes)}%)"]

    research = load(run / "research.json")
    if research:
        types = Counter(s["type"] for s in research["sources"])
        out += ["", f"RESEARCH: {len(research['sources'])} sources {dict(types)} | "
                    f"warnings {len(research.get('warnings', []))}"]
    claims = load(run / "claims.json")
    if claims:
        out += [f"CLAIMS: {claims['counts']} | flagged {len(claims['blocked'])} | repaired {claims['repaired']}"]
        out += [f"  flagged: ({c['status']}) {c['text']}" for c in claims["blocked"][:6]]
    guard = load(run / "visual_guard.json", [])
    out += [f"NUMBER GUARD: {len(guard)} fixes"] + [f"  {g}" for g in guard[:6]]

    ass = run / "captions.ass"
    if ass.exists():
        ev = [(secs(m[0]), secs(m[1])) for m in re.findall(r"Dialogue: 0,([\d:.]+),([\d:.]+),", ass.read_text(encoding="utf-8"))]
        overlaps = sum(1 for a, b in zip(ev, ev[1:]) if b[0] < a[1] - 0.001)
        out += [f"CAPTIONS: {len(ev)} events | overlaps {overlaps} | shortest {min(e - s for s, e in ev):.2f}s"]

    videos = sorted((run / "video").glob("*.mp4"), key=lambda p: p.stat().st_mtime)
    if videos:
        total = data["total_sec"]
        sheet = run / "review_sheet.png"
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(videos[-1]),
                        "-vf", f"fps={24 / total:.5f},scale=240:-1,tile=6x4", "-frames:v", "1", str(sheet)])
        out += ["", f"Contact sheet: {sheet}  (attach this)"]
    report = "\n".join(out)
    (run / "review.txt").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main(sys.argv[1])