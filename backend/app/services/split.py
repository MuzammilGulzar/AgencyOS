"""Cut long scenes into sentence-sized pieces, so the picture changes as fast as the idea does.

A scene that holds two or three sentences gets one picture, and that picture can only follow the first
sentence. This module cuts each scene at sentence ends (and, for long sentences, at commas or pauses), using
the word timestamps from the voiceover. Plain code, no model request. The audio is untouched: the cuts fall in
the silence between words, so the pieces still add up to exactly the same running time.
"""
import re

STRONG = re.compile(r"[.!?]['\")\]]*$")
WEAK = re.compile(r"[,;:—-]['\")\]]*$")
# a phrase usually starts here: cutting before these words keeps each piece a complete thought
PHRASE = {"with", "and", "to", "that", "which", "while", "because", "but", "so", "like", "for", "from", "by",
          "where", "when", "than", "into", "instead", "without", "across", "between", "through", "unlike", "then",
          "or", "among", "about", "around", "after", "before", "if", "how", "who", "whose", "might", "could", "can",
          "may", "will", "would", "should", "must", "does", "did", "is", "are", "was", "were", "lets", "let"}
DANGLING = {"a", "an", "the", "more", "this", "that", "its", "their", "his", "her", "of", "to", "is",
            "are", "as", "very", "many", "how", "some", "any", "not", "it", "we", "you", "they", "be", "been",
            "and", "or", "but", "so", "with", "for", "from", "by", "in", "on", "at"}   # a piece never ends on these
MIN_WORDS = 3   # a piece shorter than this is only a fragment


def _boundaries(ws: list[dict], t0: float, t1: float, max_sec: float, min_sec: float) -> list[int]:
    """Indexes i such that a cut falls after word i. A piece lasts from one cut (the middle of the pause
    between two words) to the next, so its length counts the silence the viewer actually sits through."""
    if len(ws) < 2:
        return []

    def strength(i: int) -> int:
        gap = ws[i + 1]["start"] - ws[i]["end"]
        if STRONG.search(ws[i]["word"]):
            return 3
        if WEAK.search(ws[i]["word"]):
            return 2
        if gap >= 0.35:
            return 1   # a long pause
        nxt = re.sub(r"[^a-z]", "", ws[i + 1]["word"].lower())
        here = re.sub(r"[^a-z]", "", ws[i]["word"].lower())
        return 1 if nxt in PHRASE and here not in DANGLING else 0   # the start of a new phrase: only used for a piece that is too long

    def at(i: int) -> float:  # time of the cut after word i (i = -1 is the scene start, last word is its end)
        if i < 0:
            return t0
        if i >= len(ws) - 1:
            return t1
        return (ws[i]["end"] + ws[i + 1]["start"]) / 2

    cuts = [i for i in range(len(ws) - 1) if strength(i) == 3]

    def spans():
        edges = [-1] + cuts + [len(ws) - 1]
        return [(edges[k], edges[k + 1]) for k in range(len(edges) - 1)]   # (cut before, cut after)

    for _ in range(12):  # split any piece that is still too long at its best comma or pause
        changed = False
        for e0, e1 in spans():
            if at(e1) - at(e0) <= max_sec:
                continue
            mid = (at(e0) + at(e1)) / 2
            cand = [i for i in range(e0 + 1, e1) if strength(i) >= 1
                    and at(i) - at(e0) >= min_sec and at(e1) - at(i) >= min_sec
                    and i - e0 >= MIN_WORDS and e1 - i >= MIN_WORDS]
            if cand:
                cuts = sorted(cuts + [min(cand, key=lambda i: (-strength(i), abs(at(i) - mid)))])
                changed = True
                break
        if not changed:
            break

    # a piece shorter than min_sec joins its neighbour, unless that would make a very long piece
    for _ in range(20):
        sp = spans()
        if len(sp) == 1:
            break
        done = True
        for k, (e0, e1) in enumerate(sp):
            if at(e1) - at(e0) >= min_sec:
                continue
            j = k + 1 if k < len(sp) - 1 else k - 1
            lo, hi = min(k, j), max(k, j)
            if at(sp[hi][1]) - at(sp[lo][0]) <= max_sec * 1.4:
                cuts.remove(sp[lo][1])
                done = False
                break
        if done:
            break
    return cuts


def split_scenes(data: dict, words: list[dict], max_sec: float = 2.4, min_sec: float = 1.2) -> dict:
    """Return data with scenes cut into pieces. Narration is taken from the spoken words, in order."""
    out, number = [], 1
    scenes = data["scenes"]
    for si, s in enumerate(scenes):
        t0, t1 = s["start_sec"], s["end_sec"]
        lo = t0 - 0.1 if si == 0 else t0 - 0.02
        ws = [w for w in words if lo <= w["start"] < t1 - 0.02]
        if len(ws) < 4 or s["duration_sec"] <= max_sec:
            out.append({**s, "number": number})
            number += 1
            continue
        cuts = _boundaries(ws, t0, t1, max_sec, min_sec)
        edges = [-1] + cuts + [len(ws) - 1]
        times = [t0] + [round((ws[i]["end"] + ws[i + 1]["start"]) / 2, 2) for i in cuts] + [t1]
        for k in range(len(edges) - 1):
            a, b = edges[k] + 1, edges[k + 1]
            piece = {**s, "number": number,
                     "narration": re.sub(r" -(?=\w)", "-", " ".join(w["word"] for w in ws[a:b + 1])).strip(),
                     "start_sec": times[k], "end_sec": times[k + 1],
                     "duration_sec": round(times[k + 1] - times[k], 2)}
            piece["estimated_sec"] = piece["duration_sec"]
            if k > 0:
                piece["on_screen_text"] = ""
            out.append(piece)
            number += 1
    new = {**data, "scenes": out}
    return new