"""Cue times for animated steps: each step appears when the narrator says it.

For every graphic scene we look at its labels (flow steps, bullets, timeline years, chart categories...),
find where each one is spoken in the word timestamps, and store the time in seconds from the start of the
scene as spec["cues"] (main list) and spec["cues2"] (second list: a result, a source, a right-hand column,
or the chosen options). Templates use them when present and fall back to their fixed schedule otherwise.
"""
import re

LEAD = 0.12      # show a step slightly before the word, so the picture meets the voice
MIN_GAP = 0.3    # steps never closer than this
STOP = set("""a an the of in on at to for with and or is are be it this that from by as into over under then
them they its their each every""".split())


def _norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def _stem(w: str) -> str:
    w = _norm(w)
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def label_tokens(label: str) -> list[str]:
    toks = [_stem(x) for x in re.findall(r"[A-Za-z0-9']+", label) if _norm(x) not in STOP and len(_norm(x)) > 1]
    return [t for t in toks if t]


def _find(toks: list[str], words: list[str], start: int) -> int | None:
    """Earliest word where the label is best matched: the word is one of its tokens and most of
    the label's tokens occur in the next few words."""
    if not toks:
        return None
    win, need = len(toks) + 3, max(1, (len(toks) + 1) // 2)
    best = None
    for i in range(start, len(words)):
        if words[i] not in toks:
            continue
        hits = sum(1 for t in toks if t in words[i:i + win])
        if hits >= need and (best is None or hits > best[0]):
            best = (hits, i)
            if hits == len(toks):
                break
    return best[1] if best else None


def cue_times(labels: list[str], scene_words: list[dict], scene_start: float, dur: float,
              as_year: bool = False, shared: set | None = None) -> list[float] | None:
    """Seconds from the scene start for each label, or None if too few labels could be found.
    `shared` holds words that appear in several labels of the scene: they say nothing about which one
    is being spoken ("Key Signals" / "Lesser Signals"), so they are ignored unless nothing else is left."""
    if not labels or not scene_words:
        return None
    words = [_stem(w["word"]) for w in scene_words]
    found, last = [], 0
    for lab in labels:
        toks = [_norm(lab)] if as_year else label_tokens(lab)
        if shared and not as_year:
            toks = [t for t in toks if t not in shared] or toks
        idx = _find(toks, words, last)
        if idx is None:
            idx = _find(toks, words, 0)
        found.append(idx)
        if idx is not None:
            last = idx
    matched = [i for i, f in enumerate(found) if f is not None]
    if len(matched) < (len(labels) + 1) // 2:
        return None
    times = [None if f is None else max(scene_words[f]["start"] - scene_start - LEAD, 0.25) for f in found]
    # fill the labels that were not found by spacing them between the neighbours that were
    first, lastm = matched[0], matched[-1]
    for i in range(len(times)):
        if times[i] is not None:
            continue
        if i < first:
            times[i] = 0.3 + (times[first] - 0.3) * (i + 1) / (first + 1)
        elif i > lastm:
            times[i] = times[lastm] + 0.5 * (i - lastm)
        else:
            a = max(j for j in matched if j < i)
            b = min(j for j in matched if j > i)
            times[i] = times[a] + (times[b] - times[a]) * (i - a) / (b - a)
    out, prev = [], -MIN_GAP
    for x in times:  # steps appear in order, never on top of each other, never after the scene ends
        x = min(max(x, prev + MIN_GAP), max(dur - 0.4, 0.5))
        out.append(round(x, 3))
        prev = x
    return out


def labels_for(spec: dict) -> tuple[list[str], list[str], bool]:
    """(main labels, second labels, main labels are years). Same filtering and limits as the templates."""
    tpl, lay = spec.get("template"), spec.get("layout", "none")
    items = [x for x in spec.get("items") or [] if x]
    items2 = [x for x in spec.get("items2") or [] if x]
    if tpl == "bullet_reveal":
        return [b for b in spec.get("bullets") or [] if b][:4], [], False
    if tpl in ("bar_chart", "donut", "line_chart"):
        n = min(len(spec.get("labels") or []), len(spec.get("values") or []), 6)
        return list(spec["labels"][:n]), [], False
    if tpl == "timeline" and items2:      # marks are words said aloud ("seconds", "hours"): cue them like labels
        return items2[:min(len(spec.get("labels") or []), 5)], [], False
    if tpl == "timeline":
        n = min(len(spec.get("labels") or []), len(spec.get("values") or []), 5)
        order = sorted(range(n), key=lambda i: spec["values"][i])
        return [str(int(spec["values"][i])) for i in order], [], True
    if tpl == "icon_row":
        return items[:3], [], False
    if tpl in ("chat", "panel", "checklist"):
        return items[:{"chat": 5, "panel": 7, "checklist": 6}[tpl]], [], False
    if tpl == "broll":
        head = (spec.get("headline") or "").strip()
        return ([head] if head else []), [], False
    if tpl == "diagram":
        if lay == "flow":
            return items[:5], [], False
        if lay == "fan_in":
            return items[:5], items2[:1], False
        if lay == "fan_out":
            return items[:5], items2[:1], False
        if lay == "pick":
            return [], items2, False
        if lay == "compare":
            return items[:4], items2[:4], False
    return [], [], False


def attach_cues(data: dict, words: list[dict]) -> int:
    """Add cue times to every graphic scene. Returns how many scenes got cues."""
    count, t_acc = 0, 0.0
    for s in data["scenes"]:
        start = s.get("start_sec", t_acc)
        dur = s["duration_sec"]
        t_acc = start + dur
        spec = (s.get("graphic") or {}).get("spec")
        if not spec or (s.get("clip") and spec.get("template") != "broll"):
            continue
        spec["cues"], spec["cues2"] = [], []
        l1, l2, year = labels_for(spec)
        counts: dict = {}
        for lab in l1 + l2:
            for t in set(label_tokens(lab)):
                counts[t] = counts.get(t, 0) + 1
        shared = {t for t, n in counts.items() if n > 1}
        sw = [w for w in words if start - 0.15 <= w["start"] < start + dur + 0.2]
        c1 = cue_times(l1, sw, start, dur, as_year=year, shared=shared) if l1 else None
        c2 = cue_times(l2, sw, start, dur, shared=shared) if l2 else None
        lay = spec.get("layout")
        if lay == "compare" and not (c1 and c2):  # two columns are timed together or not at all
            c1 = c2 = None
        if spec.get("template") == "diagram" and c1 and c2:
            last = max(dur - 0.4, 0.5)
            if lay == "fan_in":      # the result appears after the things that feed it
                c2 = [round(min(max(c2[0], c1[-1] + 0.4), last), 3)]
            elif lay == "fan_out":   # the source appears before what it splits into
                c2 = [0.25]
                c1 = [round(min(max(x, 0.65 + 0.3 * i), last), 3) for i, x in enumerate(c1)]
        if c1:
            spec["cues"] = c1
        if c2:
            spec["cues2"] = c2
        count += bool(c1 or c2)
    return count