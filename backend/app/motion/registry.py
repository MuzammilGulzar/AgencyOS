"""Visual registry: what each visual can do, and the rules that choose between them.

Add a new visual in Phase 2+ by adding one entry here and one function in templates.py.
`available=False` entries are planned: the planner may mention them in `ideal_visual`
but the engine will not pick them yet.
"""
import re

VISUALS = {
    "footage": dict(available=True, text_card=False, needs="concrete", fallback="bullet_reveal",
                    desc="real stock video of something a camera can film (place, person, object, nature)"),
    "title_card": dict(available=True, text_card=True, needs="", fallback="bullet_reveal",
                       desc="one key statement as big text; the weakest visual"),
    "bullet_reveal": dict(available=True, text_card=True, needs="", fallback="title_card",
                          desc="heading plus 2-4 short points that appear one by one"),
    "big_number": dict(available=True, text_card=False, needs="number", fallback="title_card",
                       desc="one figure or year from the narration, shown large"),
    "bar_chart": dict(available=True, text_card=False, needs="numbers", fallback="bullet_reveal",
                      desc="2-6 bars; only when the narration states 2 or more comparable figures"),
    "diagram": dict(available=True, text_card=False, needs="", fallback="bullet_reveal", repeat_ok=True,
                    desc="animated diagram: steps in a flow, many items feeding one result, or A versus B "
                         "columns; use it for mechanisms, processes and comparisons"),
    "icon_row": dict(available=True, text_card=False, needs="", fallback="diagram", repeat_ok=True,
                     desc="one to three big round icons with a 1-3 word label each, joined by an arrow, a plus or VS; "
                          "use it for who/what is involved, A leads to B, A plus B, A versus B"),
    "timeline": dict(available=True, text_card=False, needs="dates", fallback="bullet_reveal",
                     desc="2-5 dated events in order; only when the narration states 2 or more years"),
    "donut": dict(available=True, text_card=False, needs="pct", fallback="big_number",
                  desc="share of a whole as a ring; only when the narration states percentages"),
    "line_chart": dict(available=True, text_card=False, needs="numbers3", fallback="bar_chart",
                       desc="a trend over time or steps; only when the narration states 3 or more figures"),
    "cta_card": dict(available=True, text_card=True, needs="last", fallback="title_card",
                     desc="closing call to action; last beat only"),
    # planned: map, timeline, line_chart
}

NUM = re.compile(r"\d[\d,.]*")
YEAR = re.compile(r"\b(?:1[0-9]|20)\d\d\b")
PCT = re.compile(r"\d+(?:\.\d+)?\s*(?:%|percent)", re.I)


def available() -> list[str]:
    return [k for k, v in VISUALS.items() if v["available"]]


def describe() -> str:
    return "\n".join(f"- {k}: {v['desc']}" for k, v in VISUALS.items() if v["available"])


def _ok(name: str, narration: str, is_last: bool, concrete: bool) -> bool:
    v = VISUALS.get(name)
    if not v or not v["available"]:
        return False
    need, n = v["needs"], len(NUM.findall(narration))
    return not ((need == "concrete" and not concrete) or (need == "number" and n < 1)
                or (need == "numbers" and n < 2) or (need == "numbers3" and n < 3)
                or (need == "dates" and len(set(YEAR.findall(narration))) < 2)
                or (need == "pct" and not PCT.search(narration)) or (need == "last" and not is_last))


def enforce(beats: list, scenes: list[dict], claims: list[dict], kind: str = "short") -> tuple[list, list[str]]:
    """Make the planner's choices legal. Returns (beats, log). Idempotent."""
    by_num = {s["number"]: s for s in scenes}
    log, prev, run = [], None, 0
    last_no = max(by_num) if by_num else 0
    for b in beats:
        text = by_num.get(b.scene_number, {}).get("narration", "")
        last = b.scene_number == last_no
        b.source_ids = sorted({sid for i in b.claim_ids if 0 <= i < len(claims)
                               for sid in claims[i].get("source_ids", [])})
        want = b.visual
        for cand in (b.visual, b.fallback, VISUALS.get(b.visual, {}).get("fallback"), "title_card"):
            if cand and _ok(cand, text, last, b.concrete):
                b.visual = cand
                break
        if b.visual != want:
            log.append(f"scene {b.scene_number}: {want} not allowed here, using {b.visual}")
        if b.visual == prev and not VISUALS[b.visual].get("repeat_ok"):
            for cand in (b.fallback, VISUALS[b.visual]["fallback"]):
                if cand != prev and _ok(cand, text, last, b.concrete):
                    log.append(f"scene {b.scene_number}: {b.visual} repeated, using {cand}")
                    b.visual = cand
                    break
        if b.visual == "diagram" and run >= 2:   # a third diagram in a row is monotony: use the fallback
            for cand in (b.fallback, VISUALS["diagram"]["fallback"]):
                if cand != "diagram" and _ok(cand, text, last, b.concrete):
                    log.append(f"scene {b.scene_number}: third diagram in a row, using {cand}")
                    b.visual = cand
                    break
        run = run + 1 if b.visual == "diagram" else 0
        prev = b.visual
    return beats, log


def text_share(beats: list) -> tuple[int, int]:
    return sum(VISUALS[b.visual]["text_card"] for b in beats if b.visual in VISUALS), len(beats)