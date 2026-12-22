"""The editor's decisions in plain code, and the quality gate that checks them.

assign_looks   gives every scene a LOOK, a camera move and a backdrop:
                 broll    clean footage with one small label (the footage is the picture)
                 overlay  footage dimmed behind an animated graphic
                 graphic  the plain animated background (only when no footage could be found)
               Rules: a scene with its own footage is always broll; a scene that is only a text card becomes broll
               over its backdrop (never two clean shots in a row); everything else is an overlay. Flow diagrams with
               three steps or fewer are drawn as icon rows, unless the scene before already was one.
quality_gate   scores the finished plan against the owner's rules for a fast, graphics-heavy Short, repairs what
               plain code can repair, and writes the scorecard. No model request.
"""
import re
from pathlib import Path

from ..motion.icons import pick_icon
from .scriptcheck import STOP, words

CAMS = ["push_in", "pan_left", "pull_out", "pan_right"]
LOW_INFO = {"title_card", "bullet_reveal", "cta_card"}
DIM_CLEAN, DIM_OVERLAY = 0.9, (0.38, 0.44, 0.4)


def cam_for(beat, i: int) -> str:
    text = (getattr(beat, "camera_movement", "") or "").lower()
    for key, cam in (("pull", "pull_out"), ("out", "pull_out"), ("pan left", "pan_left"), ("pan right", "pan_right"),
                     ("tilt up", "tilt_up"), ("tilt down", "tilt_down"), ("static", "static"), ("push", "push_in"),
                     ("in", "push_in")):
        if key in text:
            return cam
    return CAMS[i % len(CAMS)]


def key_term(scene: dict, spec: dict | None) -> str:
    """One to three words worth showing as a label: the graphic's own headline or first label, else the longest word."""
    spec = spec or {}
    for cand in [spec.get("headline"), *(spec.get("items") or []), *(spec.get("bullets") or [])]:
        cand = (cand or "").strip()
        if cand and cand.lower() not in ("key idea", "key idea.") and len(cand.split()) <= 4:
            return " ".join(cand.split()[:3])
    ws = [w for w in words(scene["narration"]) if w.lower() not in STOP and len(w) > 4]
    return max(ws, key=len) if ws else ""


def _broll_spec(scene: dict, spec: dict | None) -> dict:
    term = key_term(scene, spec)
    return {"scene_number": scene["number"], "template": "broll", "headline": term, "subline": "",
            "icon": pick_icon(term, "none") if term else "none", "layout": "none", "items": [], "items2": [],
            "bullets": [], "labels": [], "values": [], "cues": [], "cues2": []}


LIGHT = {"imagine", "run", "runs", "use", "uses", "match", "matches", "flow", "flows", "drives", "drive", "changes",
         "make", "makes", "made", "keeps", "keep", "hold", "holds", "get", "gets", "let", "letting", "say", "is", "are",
         "means", "mean", "can", "be", "do", "does", "thing", "things"}
DASHES = ("\u2010", "\u2011", "\u2012", "\u2013", "\u2212")


def _plain(text):
    for d in DASHES:
        text = text.replace(d, "-")
    return text


def _tidy_spec(scene: dict) -> None:
    """Plain dashes everywhere; labels that are only a light verb are dropped; steps follow the order of the sentence."""
    for k in ("title", "narration", "location"):
        if isinstance(scene.get(k), str):
            scene[k] = _plain(scene[k])
    spec = (scene.get("graphic") or {}).get("spec")
    if not spec:
        return
    for k in ("headline", "subline"):
        spec[k] = _plain(spec.get(k) or "")
    for k in ("items", "items2", "bullets", "labels"):
        spec[k] = [_plain(x) for x in spec.get(k) or []]
    if spec.get("carry"):      # a built-up picture keeps the order the plan gave it
        return
    if not ((spec.get("template") == "diagram" and spec.get("layout") == "flow") or
            (spec.get("template") == "icon_row" and spec.get("layout") in (None, "none", "arrow", "plus"))):
        return
    items = [x for x in spec.get("items") or [] if x]
    icons = list(spec.get("icons") or []) + [""] * len(items)
    keep = [i for i, x in enumerate(items) if x.lower().strip() not in LIGHT]
    if keep and len(keep) < len(items):
        items, icons = [items[i] for i in keep], [icons[i] for i in keep]
    low = [x.lower() for x in items]   # an item that is only part of another item is repeated text
    keep = [i for i, x in enumerate(low) if not any(x != y and x in y for y in low)]
    if keep and len(keep) < len(items):
        items, icons = [items[i] for i in keep], [icons[i] for i in keep]
    ws = [w.lower() for w in words(scene["narration"])]

    def pos(label):
        toks = [t.lower() for t in words(label)]
        for tok in toks:                      # the exact word first
            if tok in ws:
                return ws.index(tok)
        for tok in toks:                      # then a shared stem (plural, -ing, -ed)
            for j, w in enumerate(ws):
                if len(tok) >= 6 and len(w) >= 6 and tok[:6] == w[:6]:
                    return j
        return 999
    order = sorted(range(len(items)), key=lambda i: (pos(items[i]), i))
    spec["items"] = [items[i] for i in order]
    spec["icons"] = [icons[i] for i in order] if any(icons) else []
    if spec.get("template") == "diagram" and len(spec["items"]) < 2:   # one step is not a flow: one big badge instead
        spec.update(template="icon_row", layout="none")


FILM_ROLES = {"hook", "establish_place", "emotional_impact"}
GRAPHIC_ROLES = {"explain_process", "show_statistic", "show_comparison", "show_timeline", "present_evidence"}


def footage_need(beat) -> int:
    """How much this beat needs real footage, from the planner's own notes (plain code, no request).
    3+ = a camera shot is the best picture; 1-2 = footage helps; 0 or less = a drawn graphic explains it better."""
    if beat is None:
        return 0
    role = getattr(beat, "role", "")
    n = 0
    if role in FILM_ROLES:
        n += 2
    elif role == "conclusion":
        n += 1
    if getattr(beat, "concrete", False):
        n += 1
    if getattr(beat, "visual", "") in ("footage", "stock"):
        n += 2
    if getattr(beat, "tangent", False):
        n -= 1
    if role in GRAPHIC_ROLES and not getattr(beat, "concrete", False):
        n -= 1
    return n


def _single(spec) -> bool:
    """A scene whose graphic is only one label or badge: footage can be the picture."""
    if not spec:
        return True
    t = spec.get("template")
    if t in LOW_INFO or t == "broll":
        return True
    return t == "icon_row" and len([x for x in spec.get("items") or [] if x]) <= 1


def _badge_spec(scene: dict, spec: dict | None) -> dict | None:
    """A bare text card with no footage becomes one big picture badge instead of a text card."""
    term = key_term(scene, spec)
    if not term or (spec or {}).get("template") == "cta_card":
        return None
    return {"scene_number": scene["number"], "template": "icon_row", "headline": "", "subline": "",
            "icon": "none", "layout": "none", "items": [term], "items2": [], "bullets": [], "labels": [],
            "values": [], "icons": [((spec or {}).get("icons") or [""])[0] or pick_icon(term, "bulb")],
            "cues": [], "cues2": []}


def assign_looks(data: dict, beats: dict | None = None, cfg: dict | None = None) -> list[str]:
    """Set scene['look'], scene['cam'], scene['bg'] and possibly a new spec for every scene. Returns the looks.

    Footage is used only where it is NEEDED: the planner says a camera could film it (footage_need), or the
    graphic is just one label. Everything else is a drawn graphic on the plain animated background.
    At most cfg['max_scene_share'] (default 40%) of the scenes use footage; the strongest needs win."""
    cfg = cfg or {}
    beats = beats or {}
    scenes = data["scenes"]
    n = len(scenes)
    for s in scenes:
        _tidy_spec(s)

    # pass 1: which scenes want footage, and how much
    forced = set(cfg["plan_footage"]) if cfg.get("plan_footage") is not None else None
    cand = {}
    for i, s in enumerate(scenes):
        spec = (s.get("graphic") or {}).get("spec")
        need = footage_need(beats.get(s["number"]))
        if forced is not None:                      # the video plan already decided, piece by piece
            need = 3 if s["number"] in forced else 0
        if s.get("clip"):
            cand[i] = ("broll", 99)
        elif s.get("bg") and _single(spec) and need >= 1:
            cand[i] = ("broll", 10 + need)
        elif s.get("bg") and need >= 3:
            cand[i] = ("broll", 10 + need) if forced is not None else ("overlay", need)
    cap = max(1, round(cfg.get("max_scene_share", 0.4) * n))
    keep = set()
    for i, (kind, score) in sorted(cand.items(), key=lambda kv: (-kv[1][1], kv[0])):
        if len(keep) < cap or scenes[i].get("clip"):
            keep.add(i)

    # pass 2: apply, in story order
    looks, prev_tpl, prev_look = [], None, None
    for i, s in enumerate(scenes):
        spec = (s.get("graphic") or {}).get("spec")
        s["cam"] = cam_for(beats.get(s["number"]), i)
        kind = cand[i][0] if i in keep else None
        clip = s.get("clip")
        if clip and not s.get("bg"):
            s["bg"] = {"file": clip["file"], "start": 0.0, "dim": DIM_CLEAN, "id": clip.get("id")}
        if kind == "broll" and prev_look == "broll" and not clip:
            kind = "overlay"      # never two clean shots in a row
        if kind == "broll":
            s["bg"]["dim"] = DIM_CLEAN
            s["graphic"] = {"spec": _broll_spec(s, spec)}
            look = "broll"
        elif kind == "overlay":
            s["bg"]["dim"] = DIM_OVERLAY[i % 3]
            look = "overlay"
        else:
            s["bg"] = None
            look = "graphic"
            if not spec or spec.get("template") in ("title_card", "bullet_reveal", "broll"):
                badge = _badge_spec(s, spec)
                if badge:
                    s["graphic"] = {"spec": badge}
        spec = (s.get("graphic") or {}).get("spec")
        if (spec and spec.get("template") == "diagram" and spec.get("layout") == "flow"
                and 1 <= len([x for x in spec.get("items") or [] if x]) <= 3 and prev_tpl != "icon_row"):
            spec.update(template="icon_row", layout="arrow")
        prev_tpl = (spec or {}).get("template")
        prev_look = look
        s["look"] = look
        looks.append(look)
    _thin_icon_rows(scenes)
    return looks


def _thin_icon_rows(scenes, max_share=0.55):
    """icon_row is the fastest graphic, but a video of only badges is monotone. Never two in a row, and
    at most about a third of the scenes; the extras become flow diagrams (same items, different picture)."""
    def spec_of(s):
        return (s.get("graphic") or {}).get("spec")

    def to_diagram(s):
        sp = spec_of(s)
        if sp and len([x for x in sp.get("items") or [] if x]) >= 2:
            sp.update(template="diagram", layout="flow")      # the icons stay: every box keeps its picture
            return True
        return False

    prev = None
    for s in scenes:
        sp = spec_of(s)
        if sp and sp.get("template") == "icon_row" and prev == "icon_row":
            to_diagram(s)
        prev = (spec_of(s) or {}).get("template")
    rows = [s for s in scenes if (spec_of(s) or {}).get("template") == "icon_row"]
    over = len(rows) - int(max_share * len(scenes))
    for s in rows[1::2]:
        if over <= 0:
            break
        if to_diagram(s):
            over -= 1


# ---------------------------------------------------------------------------------------------- quality gate

def _text_card(s: dict) -> bool:
    spec = (s.get("graphic") or {}).get("spec") or {}
    return s.get("look") == "graphic" and spec.get("template") in LOW_INFO


def quality_gate(data: dict, cfg: dict | None = None) -> dict:
    """Score the plan and repair what plain code can repair. Returns the scorecard."""
    cfg = cfg or {}
    max_piece = cfg.get("max_piece_sec", 3.6)
    target_avg = cfg.get("target_avg_sec", 2.8)
    min_footage = cfg.get("min_footage_share", 0.15)
    max_footage = cfg.get("max_footage_share", 0.5)
    max_text = cfg.get("max_text_share", 0.15)
    scenes = data["scenes"]
    n = len(scenes) or 1
    issues, fixed, score = [], [], 100

    # 1. coverage: every scene must show something
    for s in scenes:
        spec = (s.get("graphic") or {}).get("spec")
        if not spec and not s.get("clip"):
            s["graphic"] = {"spec": {"scene_number": s["number"], "template": "title_card",
                                     "headline": key_term(s, None) or s["title"], "subline": "", "icon": "none",
                                     "layout": "none", "items": [], "items2": [], "bullets": [], "labels": [],
                                     "values": [], "cues": [], "cues2": []}}
            fixed.append(f"scene {s['number']}: had no picture, gave it a title card")
        elif spec and spec.get("template") == "diagram" and len([x for x in spec.get("items") or [] if x]) < 2 \
                and spec.get("layout") != "compare":
            spec.update(template="title_card", headline=spec.get("headline") or key_term(s, spec), layout="none")
            fixed.append(f"scene {s['number']}: empty diagram, now a title card")

    # 2. pace
    durs = [s["duration_sec"] for s in scenes]
    avg, longest = sum(durs) / n, max(durs)
    if avg > target_avg:
        issues.append(f"pace: average scene {avg:.1f}s (target {target_avg}s or less)")
        score -= 15
    slow = [s["number"] for s in scenes if s["duration_sec"] > max_piece]
    if slow:
        issues.append(f"pace: scenes {slow} hold one picture for over {max_piece}s")
        score -= min(15, 5 * len(slow))

    # 3. footage and graphics balance
    def has_clip(s):
        b = s.get("bg")
        return bool(b and b.get("file") and Path(b["file"]).exists() and Path(b["file"]).stat().st_size > 1000)
    foot = sum(1 for s in scenes if s.get("look") in ("broll", "overlay") and has_clip(s)) / n
    lost = [s["number"] for s in scenes if s.get("bg") and not has_clip(s)]
    if lost:
        issues.append(f"backdrops: the clip file is missing for scenes {lost}: they will show the plain background")
    if foot < min_footage:
        issues.append(f"footage: only {foot:.0%} of scenes have footage (target {min_footage:.0%}+)")
        score -= 10
    if foot > max_footage:
        issues.append(f"footage: {foot:.0%} of scenes use footage (limit {max_footage:.0%}): use it only where needed")
        score -= 15
    text = sum(1 for s in scenes if _text_card(s)) / n
    if text > max_text:
        issues.append(f"text cards: {text:.0%} of scenes are plain text (limit {max_text:.0%})")
        score -= 10

    # 4. repetition: never three of the same template or the same look in a row
    for key, label in (("template", "template"),):
        run, bad = 1, []
        seq = [((s.get("graphic") or {}).get("spec") or {}).get("template") if key == "template" else s.get("look")
               for s in scenes]
        for i in range(1, len(seq)):
            run = run + 1 if seq[i] == seq[i - 1] and seq[i] is not None else 1
            if run >= 4:
                bad.append(scenes[i]["number"])
        if bad:
            issues.append(f"repetition: four or more {label}s in a row at scenes {bad}")
            score -= min(10, 3 * len(bad))

    # 5. every graphic scene is timed to the voice
    untimed = [s["number"] for s in scenes if (s.get("graphic") or {}).get("spec", {}).get("template")
               in ("diagram", "icon_row", "bullet_reveal", "chat", "panel", "checklist") and not (s["graphic"]["spec"].get("cues"))]
    if untimed:
        issues.append(f"sync: scenes {untimed} are not timed to the voice")
        score -= min(10, 2 * len(untimed))

    # 6. graphics strictness: real nouns as labels, pictures that differ from one scene to the next
    def labels_of(s):
        sp = (s.get("graphic") or {}).get("spec") or {}
        return [x for x in (sp.get("items") or []) if x] if sp.get("template") in ("icon_row", "diagram") else []

    def icons_of(s):
        sp = (s.get("graphic") or {}).get("spec") or {}
        labs = labels_of(s)
        given = list(sp.get("icons") or [])
        return tuple((given[i] if i < len(given) and given[i] else pick_icon(l, "bulb")) for i, l in enumerate(labs))

    weak = [s["number"] for s in scenes for l in labels_of(s)
            if l.lower() in LIGHT or (len(l.split()) == 1 and l.lower().endswith("ly") and l.lower() != "family"
                                      and ((s.get("graphic") or {}).get("spec") or {}).get("layout") != "versus")]
    if weak:
        weak = sorted(set(weak))
        issues.append(f"labels: scenes {weak} have a verb or adverb as a label instead of a noun")
        score -= min(10, 3 * len(weak))
    same = [b["number"] for a, b in zip(scenes, scenes[1:]) if icons_of(a) and icons_of(a) == icons_of(b)]
    if same:
        issues.append(f"repetition: scenes {same} show the same pictures as the scene before")
        score -= min(8, 2 * len(same))
    used = [ic for s in scenes for ic in icons_of(s)]
    if len(used) >= 12 and len(set(used)) < max(5, len(used) // 4):
        issues.append(f"variety: only {len(set(used))} different icons across {len(used)} pictures")
        score -= 5

    looks = {k: sum(1 for s in scenes if s.get("look") == k) for k in ("broll", "overlay", "graphic")}
    tpls: dict = {}
    for s in scenes:
        t = ((s.get("graphic") or {}).get("spec") or {}).get("template", "clip")
        tpls[t] = tpls.get(t, 0) + 1
    return {"score": max(score, 0), "passed": score >= cfg.get("min_score", 80), "scenes": len(scenes),
            "avg_scene_sec": round(avg, 2), "longest_sec": round(longest, 2), "footage_share": round(foot, 2),
            "text_share": round(text, 2), "looks": looks, "templates": tpls, "issues": issues, "fixed": fixed}