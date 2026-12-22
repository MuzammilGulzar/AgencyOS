"""The video plan: decided BEFORE any footage is searched and any graphic is drawn.

Why this exists. Until now every piece of narration got its picture on its own: the footage scout looked at one
thing, the graphics designer at another, and nobody looked at the whole video. The result was word fragments in
boxes, the same badge again and again, and footage that was there because it was available, not because it was needed.

The planner reads the whole script once (a few requests) and writes `video_plan.json` plus a readable
`video_plan.md`. For every piece of narration it decides:

    point    what the viewer must understand while this is said
    form     ONE picture type from a closed list (badge, transfer, together, versus, steps, data, footage, title)
    labels   the narrator's own key nouns (1 to 3 words each), so the picture appears when the word is spoken
    icons    one picture per label that MEANS the label (the planner may pick a metaphor)
    why      what this picture teaches that the words alone do not

Plain code then checks the plan (it never trusts it): forms and icons must be legal, labels must be nouns the
narrator really says, footage is capped and only for things a camera can film, titles are rare, no two neighbouring
pieces share the same pair of icons. The plan then DRIVES the later stages: which parts get footage (and what to
search for), and the exact graphic of every other piece. Pieces the planner cannot draw are written to
`missing_visuals`, which is the backlog for new templates.

One model request per ~12 pieces; it replaces the separate footage-planning and graphics-designing requests."""
from __future__ import annotations

import re
from typing import List, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from ..core.llm import get_llm
from ..motion.icons import HINTS, pick_icon, icon_options
from ..services.fit import grounded, toks
from ..services.flow import LIGHT, _plain, key_term

ICONS = tuple(sorted({n for n, _ in HINTS} | {"person", "gear", "check", "data", "tree"}))
LOOSE_ICONS = {"bulb", "gear", "heart", "globe", "person", "down", "up", "lock", "building", "book", "check", "data", "chart", "tree", "people"}
FORMS = ("badge", "transfer", "together", "versus", "steps", "data", "footage", "title", "chat", "panel", "checklist", "timeline")
LABELS_NEEDED = {"badge": 1, "transfer": 2, "together": 2, "versus": 2, "steps": 3, "title": 1, "footage": 1, "data": 0}
TEXT_FORMS = {"chat": 5, "panel": 7, "checklist": 6, "timeline": 4}      # forms that show the narrator's actual words
FLOW_FORMS = ("badge", "transfer", "steps")               # forms whose pictures can build up across a part
ROLES = {"chat": ("ask", "reply", "wrong", "right"), "panel": ("", "hot"), "checklist": ("yes", "no"), "timeline": None}   # timeline roles are free words: the event at each mark
FILM_ROLES = {"hook", "establish_place", "emotional_impact"}
CHUNK_PIECES = 12


class Moment(BaseModel):
    scene_number: int = Field(..., description="The piece number, exactly as listed")
    point: str = Field(..., description="One sentence: what the viewer must understand while this is said")
    form: Literal["badge", "transfer", "together", "versus", "steps", "data", "footage", "title", "chat", "panel",
                  "checklist", "timeline"]
    labels: List[str] = Field(..., description="Key nouns copied from THIS piece's narration, 1 to 3 words each. "
                              "Count depends on the form. Empty for data.")
    icons: List[str] = Field(..., description="One icon name per label from the icon list; it must mean the label")
    footage_query: str = Field("", description="Only for form footage: 2 to 4 plain stock-footage words")
    roles: List[str] = Field(default_factory=list, description="Only for chat, panel, checklist: one entry per label. "
                             "chat: ask, reply, wrong or right. panel: hot for the one highlighted line, else empty. "
                             "checklist: yes or no. timeline: the event that happens at each mark, 1-4 words from the narration.")
    images: List[str] = Field(default_factory=list, description="badge, transfer, together, versus, steps only: one entry "
                              "per label, a 1-4 word search for a REAL image of that thing ('human brain', 'computer "
                              "network', 'Henry Molaison'), or '' to keep the drawn icon. Only concrete things and named "
                              "people that appear in the narration; never an abstract word.")
    builds_on_previous: bool = Field(False, description="True when this picture ADDS to the picture of the piece before "
                                     "(same part, same form family): the earlier elements stay on screen and only the new "
                                     "label(s) appear. Use it to build one diagram, chat, list or checklist across a part.")
    carry: int = Field(0, description="Always 0; the code fills it in")
    why: str = Field(..., description="One sentence: what this picture shows that the words alone do not")


class PartPlan(BaseModel):
    part: int
    idea: str = Field(..., description="One sentence: the single idea this part must leave in the viewer's head")
    moments: List[Moment]


class VideoPlan(BaseModel):
    parts: List[PartPlan]
    missing_visuals: List[str] = Field(default_factory=list, description="Pictures you wanted but no form can draw, "
                                       "e.g. 'a map of the countries named'. Empty if none.")


SYSTEM = (
    "You are the director of a fast, graphics-heavy vertical explainer Short. You plan the WHOLE video before anything "
    "is made. Each piece of narration lasts 1.5 to 3.5 seconds and gets exactly ONE picture, which must be on screen "
    "at the moment the narrator says the thing it shows.\n"
    "For each part first write its idea (the one thing the viewer must leave with). Then for every piece write: "
    "point (what must be understood), form, labels, icons, why.\n"
    "FORMS (pick by what the sentence DOES):\n"
    "- badge: ONE big icon with a 1-3 word label. A single thing is introduced or named. 1 label.\n"
    "- transfer: A leads to / passes to / becomes B (an arrow between two icons). 2 labels, in spoken order.\n"
    "- together: A and B combine or sit side by side (a plus). 2 labels.\n"
    "- versus: A is set against B (VS). 2 labels. ONLY when the narrator contrasts them (not, but, instead, unlike...).\n"
    "- steps: three things in order (three icons joined by arrows). 3 labels, in spoken order.\n"
    "- data: the narration states a figure, percentage or year worth showing as a number or chart. No labels. Never "
    "invent figures: only when digits or a year are in the sentence.\n"
    "- footage: a REAL clip a camera can film (people at work, a place, an object) shows the idea better than any "
    "drawing. Give footage_query (2 to 4 plain stock words). One label (a short caption) and one icon.\n"
    "- chat: a conversation shown as bubbles. Use ONLY when the narrator quotes or acts out a question and answer "
    "(an example exchange). labels = the messages, each copied from the narration (up to 10 words); roles = ask, reply, "
    "wrong (an answer shown to be wrong) or right.\n"
    "- panel: an app window, prompt or note whose lines appear one by one. Use when the narrator reads out or describes "
    "what is written somewhere. labels = lines copied from the narration (up to 10 words); roles = 'hot' for the one key "
    "line to highlight, else ''.\n"
    "- checklist: rows that get ticked or crossed. Use for 'it needs X, Y and Z' or what passes and fails. labels = rows "
    "(up to 8 words, copied from the narration); roles = yes or no.\n"
    "- timeline: things happen at different points in time or over growing time spans (seconds, then hours, then years; "
    "1959, then 1970). labels = the time marks IN ORDER, each copied from the narration ('seconds', 'hours', 'years', "
    "'18 to 30 seconds'); roles = what happens at that mark, 1-4 words from the narration. A timeline needs 2 or more "
    "marks in its first piece, then grows over consecutive pieces (builds_on_previous = true, list only the NEW mark).\n"
    "- title: one key statement as big words. Rare: at most twice in the whole video, only for the hook or the last line.\n"
    "STRICT RULES:\n"
    "1. (For badge, transfer, together, versus, steps, footage) Labels are NOUNS or short noun phrases copied from THIS piece's narration (stems may differ): 'workers', "
    "'means of production', 'surplus'. Never a verb, an adverb or a sentence fragment ('run', 'made together', "
    "'collectively'), never a word the narrator does not say, never numbers or letters like A, B.\n"
    "2. Icons MEAN the label. Pick from this list only: " + ", ".join(ICONS) + ". A metaphor is welcome (lock for "
    "private ownership, people for collective). Never decorative, never the same icon twice in one picture unless the "
    "narrator repeats the idea. Do not reuse the same icon pair in neighbouring pieces.\n"
    "3. Footage only when a camera can film it AND it is the hook, a place or scene-setting, or an emotional moment. "
    "At most about one piece in three. Never footage for abstract ideas, systems, definitions or mechanisms: draw those.\n"
    "3b. BUILD UP: inside one part, set builds_on_previous = true when this piece adds to the picture before it (a "
    "diagram that grows by one box, a chat that gets its answer, a list gaining a line). Earlier elements stay on screen; "
    "list only the NEW label(s) in labels. This is how a part becomes one developing picture instead of separate cards. "
    "A build may continue into the NEXT part when the idea continues.\n"
    "4. Variety: never more than two pieces in a row with the same form. Prefer the form that matches the sentence over "
    "the one that is easiest.\n"
    "4b. LONG PIECES: a piece longer than 3.5 seconds must not be one static badge or number. Give it a picture that "
    "develops while it is spoken (transfer, steps, together, checklist) or build on the previous piece.\n"
    "4c. THE CORE IDEA: the one mechanism the video explains (how something works) must be drawn as ONE growing diagram "
    "across the pieces that describe it (builds_on_previous = true on each following piece, even across a part change), "
    "not as unrelated icons. Never film the same subject more than twice.\n"
    "4d. NO SLIDESHOW OF SINGLE ICONS: never three badges in a row. A process or sequence (experience, then working "
    "memory, then hippocampus, then cortex) is transfer or steps, and later pieces build on it. If no icon in the list "
    "means a label, choose a more concrete noun from the sentence that one does (brain, neuron, clock...), never a "
    "loose metaphor (a heart for the hippocampus, a gear for a hub).\n"
    "4e. REAL IMAGES: for a concrete thing (a body part, a machine, a place, an object) or a named person who is in "
    "the narration, set images[i] to a 1-4 word search for a real picture of it ('human brain', 'computer network', "
    "'microscope', 'Henry Molaison'). Leave '' for abstract words (consolidation, strength, process) so they keep the "
    "drawn icon. At most about one label in three, never invent a person.\n"
    "5. The first piece is the hook: footage if anything in it can be filmed, otherwise a strong badge. Never a title.\n"
    "6. The picture must show what is said in THIS piece, not the topic in general. No fact, name or number the "
    "narration does not state.\n"
    "7. If the piece needs a picture none of these forms can make (a map, a timeline of events with no dates, a crowd "
    "scene...), choose the nearest form AND add one line to missing_visuals describing what you wanted.\n"
    "8. Return every piece exactly once with the same numbers, grouped under its part."
)


# ---------------------------------------------------------------------------------------------------- the request

def _groups(data: dict) -> list[dict]:
    groups = []
    for s in data["scenes"]:
        key = (s.get("title"), s.get("location"))
        if groups and groups[-1]["key"] == key:
            groups[-1]["scenes"].append(s)
        else:
            groups.append({"key": key, "scenes": [s]})
    for i, g in enumerate(groups, 1):
        g["id"] = i
    return groups


def _describe(groups: list[dict], by_beat: dict) -> str:
    out = []
    for g in groups:
        s0 = g["scenes"][0]
        out.append(f"PART {g['id']}: {s0.get('title', '')} (mood {s0.get('mood', '')})")
        for s in g["scenes"]:
            b = by_beat.get(s["number"])
            note = ""
            if b is not None:
                note = (f"   [role {b.role}; filmable {'yes' if b.concrete else 'no'}; "
                        f"must explain: {b.explains}]")
            out.append(f"  piece {s['number']} ({s['duration_sec']}s): \"{s['narration']}\"{note}")
    return "\n".join(out)


def _ask(data: dict, groups: list[dict], by_beat: dict, topic: str) -> VideoPlan:
    script = " ".join(s["narration"] for s in data["scenes"])
    human = (f"Video topic: {topic}\n\nWhole script, for continuity:\n{script}\n\n"
             f"Plan these parts now (every piece once):\n{_describe(groups, by_beat)}")
    return get_llm().with_structured_output(VideoPlan).invoke([SystemMessage(content=SYSTEM), HumanMessage(content=human)])


def plan_video(data: dict, by_beat: dict, topic: str) -> VideoPlan:
    """The planning requests: about one per 12 pieces, parts are never split. Pieces the model skips are asked for
    once more; anything still missing is handled by plain code in finalize()."""
    groups, chunks, cur, n = _groups(data), [], [], 0
    for g in groups:
        cur.append(g)
        n += len(g["scenes"])
        if n >= CHUNK_PIECES:
            chunks.append(cur)
            cur, n = [], 0
    if cur:
        chunks.append(cur)
    parts, missing_visuals = [], []
    for chunk in chunks:
        plan = _ask(data, chunk, by_beat, topic)
        want = {s["number"] for g in chunk for s in g["scenes"]}
        got = {m.scene_number for p in plan.parts for m in p.moments}
        parts += plan.parts
        missing_visuals += plan.missing_visuals
        lost = [g for g in chunk if any(s["number"] not in got for s in g["scenes"])]
        if lost and want - got:
            print(f"          the plan skipped {len(want - got)} piece(s); asking again for those parts", flush=True)
            try:
                again = _ask(data, lost, by_beat, topic)
                have = {m.scene_number for p in parts for m in p.moments}
                for p in again.parts:
                    p.moments = [m for m in p.moments if m.scene_number not in have]
                    parts.append(p)
                missing_visuals += again.missing_visuals
            except Exception as e:
                print(f"          second request failed ({type(e).__name__}); simple badges fill the gaps", flush=True)
    return VideoPlan(parts=parts, missing_visuals=missing_visuals)


# ---------------------------------------------------------------------------------------------------- the checks

ABSTRACT_ENDINGS = ("tion", "sion", "ment", "ness", "ity", "ing", "ism", "ance", "ence")   # ideas, processes: no photo of them
ABSTRACT = {"focus", "important", "thing", "things", "way", "ways", "idea", "part", "kind", "lot", "case", "fact",
            "term", "type", "process", "approach"}


def _weak(label: str, form: str) -> bool:
    """A label that is a light verb, a lone adverb or an empty word makes a poor picture caption."""
    ws = label.lower().split()
    if not ws or all(w in LIGHT or w in ABSTRACT for w in ws) or (ws[0] in LIGHT and len(ws) <= 2):
        return True
    if form != "versus" and len(ws) <= 2 and any(w in LIGHT or w in ("together", "collectively", "just", "only", "also") for w in ws):
        return True
    return len(ws) == 1 and form != "versus" and (ws[0].endswith("ly") or ws[0] in ("together", "just", "only", "also"))


def _labels(m: Moment, narration: str, log: list[str]) -> tuple[list[str], list[int]]:
    """Cleaned labels and the positions (in the planner's list) they came from, so icons and roles stay aligned."""
    nt, out, kept = toks(narration), [], []
    text_form = m.form in TEXT_FORMS
    for k, raw in enumerate(m.labels):
        words = _plain(raw or "").strip(" .,;:!\"'").split()
        lab = " ".join(words[:10] if text_form else words[:3])
        if text_form:
            lab = lab.rstrip("?") + ("?" if (raw or "").strip().endswith("?") else "")
        if not lab or re.search(r"\d", lab) and not re.search(re.escape(lab.rstrip("?")), narration):
            continue
        if not text_form and _weak(lab, m.form):
            log.append(f"piece {m.scene_number}: weak label '{lab}' dropped")
            continue
        if not grounded(lab, nt):
            log.append(f"piece {m.scene_number}: label '{lab}' is not in the narration, dropped")
            continue
        if lab.lower() not in {x.lower() for x in out}:
            out.append(lab)
            kept.append(k)
    return out, kept


def fallback_moment(scene: dict, why: str = "plain badge: the planner gave nothing usable") -> Moment:
    term = key_term(scene, None) or "idea"
    return Moment(scene_number=scene["number"], point=scene.get("narration", ""), form="badge", labels=[term],
                  icons=[pick_icon(term, "bulb")], footage_query="", why=why)


def _repair(m: Moment, scene: dict, beat, log: list[str]) -> Moment:
    n, text = scene["number"], scene["narration"]
    role = getattr(beat, "role", "")
    labels, kept = _labels(m, text, log)
    form = m.form if m.form in FORMS else "badge"
    if form == "data" and not re.search(r"\d", text):
        log.append(f"piece {n}: data without a figure in the sentence, now a badge")
        form = "badge"
    if form == "title" and role not in ("hook", "conclusion", "transition", ""):
        log.append(f"piece {n}: a title card is not allowed here, now a badge")
        form = "badge"
    if form == "footage" and beat is not None and not (getattr(beat, "concrete", False) or role in FILM_ROLES):
        log.append(f"piece {n}: footage for something a camera cannot film, now a drawn badge")
        form = "badge"
    if form in TEXT_FORMS:
        if not labels:
            fb = fallback_moment(scene)
            log.append(f"piece {n}: {form} had no usable words, now a badge")
            return Moment(scene_number=n, point=m.point or text, form="badge", labels=fb.labels, icons=fb.icons,
                          why=m.why)
        if form == "checklist" and len(labels) < 2 and not m.builds_on_previous:
            fb = fallback_moment(scene)
            log.append(f"piece {n}: a checklist with one row is a badge")
            return Moment(scene_number=n, point=m.point or text, form="badge", labels=labels[:1] or fb.labels,
                          icons=[pick_icon(labels[0], "bulb")] if labels else fb.icons, why=m.why)
        raw = list(m.roles)
        roles = [(raw[k] if k < len(raw) else "") for k in kept]
        ok = ROLES[form]
        if form == "timeline":
            nt2 = toks(text)
            roles = [" ".join(_plain(r or "").strip(" .,;:").split()[:4]) for r in roles]
            roles = [r if (r and grounded(r, nt2)) else "" for r in roles]
            if len(labels) < 2 and not m.builds_on_previous:
                log.append(f"piece {n}: a timeline with one mark is a badge")
                return Moment(scene_number=n, point=m.point or text, form="badge", labels=labels[:1],
                              icons=[pick_icon(labels[0], "clock")], why=m.why)
        roles = [(r if form == "timeline" or r in ok else ("" if form == "panel" else ("yes" if form == "checklist" else
                  ("ask" if i % 2 == 0 else "reply")))) for i, r in enumerate(roles)]
        if form == "panel" and roles.count("hot") > 1:
            first = roles.index("hot")
            roles = [r if i == first or r != "hot" else "" for i, r in enumerate(roles)]
        why = (m.why or "").strip()
        if len(why) < 8:
            log.append(f"piece {n}: the planner gave no reason for this picture")
        return Moment(scene_number=n, point=(m.point or text).strip(), form=form, labels=labels[:TEXT_FORMS[form]],
                      icons=[], roles=roles[:TEXT_FORMS[form]], builds_on_previous=m.builds_on_previous, why=why)
    if form != "data":
        if not labels:
            fb = fallback_moment(scene)
            labels, form = fb.labels, "badge" if form != "footage" else "footage"
        need = LABELS_NEEDED[form]
        if len(labels) > need:
            if form == "badge" or form in ("title", "footage"):
                labels = labels[:1]
            elif need == 2 and len(labels) == 3:
                form, labels = "steps", labels[:3]          # three nouns in order is a chain
            else:
                labels = labels[:need]
        elif len(labels) < need:
            if form == "steps" and len(labels) == 2:
                form = "transfer"
            elif need > 1:
                log.append(f"piece {n}: {form} needs {need} labels, got {len(labels)}: now a badge")
                form = "badge"
    icons, used = [], set()
    for i, lab in enumerate(labels):
        k = kept[i] if i < len(kept) else i
        ic = m.icons[k] if k < len(m.icons) else ""
        hinted = pick_icon(lab, "")
        if ic not in ICONS or (hinted and hinted != ic and (ic in LOOSE_ICONS or (ic == "brain" and hinted == "archive"))):
            ic = hinted or pick_icon(lab, "bulb")      # a loose metaphor never beats an icon that really means the word
        if ic in used and form != "together":
            alt = pick_icon(lab, "bulb")
            ic = alt if alt not in used else next((x for x in ("bulb", "gear", "check") if x not in used), "bulb")
        used.add(ic)
        icons.append(ic)
    why = (m.why or "").strip()
    if len(why) < 8:
        log.append(f"piece {n}: the planner gave no reason for this picture")
    images = [""] * len(labels)
    if form in ("badge", "transfer", "together", "versus", "steps"):
        nt3 = toks(text)
        for i, lab in enumerate(labels):
            k = kept[i] if i < len(kept) else i
            q = " ".join(_plain(m.images[k] if k < len(m.images) else "").strip(" .,;:").split()[:4])
            if not q or not re.fullmatch(r"[A-Za-z0-9 .'\-]+", q):
                continue
            last = lab.split()[-1].lower()
            if all(w.lower() in ABSTRACT or w.lower() in LIGHT for w in lab.split()) or \
                    (not q[:1].isupper() and last.endswith(ABSTRACT_ENDINGS)):
                log.append(f"piece {n}: no image for the abstract label '{lab}'")
                continue
            if q[:1].isupper() and len(q.split()) >= 2 and not grounded(q, nt3):   # a named person must be in the narration
                log.append(f"piece {n}: image '{q}' names someone the narration does not, dropped")
                continue
            images[i] = q
    return Moment(scene_number=n, point=(m.point or text).strip(), form=form, labels=labels, icons=icons,
                  images=images, footage_query=(m.footage_query or "").strip() if form == "footage" else "", why=why,
                  builds_on_previous=m.builds_on_previous and form in FLOW_FORMS)


def _family(m: Moment):
    return "flow" if m.form in FLOW_FORMS else (m.form if m.form in TEXT_FORMS else None)


def _build_up(moments: list[Moment], data: dict, log: list[str]) -> None:
    """A moment that builds on the one before keeps its earlier elements on screen: its labels become the whole list and
    `carry` says how many are already there. Only inside one story part and one form family; otherwise it starts fresh."""
    gid = {s["number"]: g["id"] for g in _groups(data) for s in g["scenes"]}
    prev = None
    for m in moments:
        fam = _family(m)
        if m.builds_on_previous and prev is not None and fam and fam == _family(prev) \
                and m.scene_number == prev.scene_number + 1 and gid.get(m.scene_number, 0) - gid.get(prev.scene_number, 0) <= 1:
            cap = TEXT_FORMS.get(m.form, 5)
            have = {x.lower() for x in prev.labels}
            idx = [k for k, lab in enumerate(m.labels) if lab.lower() not in have]
            if idx and len(prev.labels) + len(idx) <= cap:
                m.carry = len(prev.labels)
                m.labels = prev.labels + [m.labels[k] for k in idx]
                if fam == "flow":
                    m.images = (prev.images + [""] * len(prev.labels))[:len(prev.labels)] + \
                        [(m.images[k] if k < len(m.images) else "") for k in idx]
                    m.icons = prev.icons + [m.icons[k] for k in idx]
                    for j in range(m.carry, len(m.icons)):      # no two boxes of one diagram look the same
                        if m.icons[j] in m.icons[:j]:
                            alt = [o for o in icon_options(m.labels[j]) if o not in m.icons[:j]]
                            if not alt:
                                alt = [o for o in ("archive", "neuron", "book", "clock", "bulb", "shield", "chart", "key")
                                       if o not in m.icons]
                            m.icons[j] = alt[0] if alt else m.icons[j]
                    m.form = "badge" if len(m.labels) == 1 else ("transfer" if len(m.labels) == 2 else "steps")
                else:
                    m.roles = prev.roles + [(m.roles[k] if k < len(m.roles) else "") for k in idx]
            else:
                m.builds_on_previous = False
                log.append(f"piece {m.scene_number}: cannot build on the picture before (nothing new or too many), starts fresh")
        else:
            if m.builds_on_previous:
                log.append(f"piece {m.scene_number}: build-up refused (not the next piece, or a different picture type), starts fresh")
            m.builds_on_previous = False
        prev = m


def finalize(plan: VideoPlan, data: dict, by_beat: dict, cfg: dict | None = None) -> tuple[list[Moment], list[str]]:
    """Every piece gets exactly one legal moment. Returns (moments in story order, log of repairs)."""
    cfg = cfg or {}
    log: list[str] = []
    got = {}
    for p in plan.parts:
        for m in p.moments:
            got.setdefault(m.scene_number, m)
    moments = []
    for s in data["scenes"]:
        m = got.get(s["number"])
        if m is None:
            log.append(f"piece {s['number']}: not planned, simple badge")
            m = fallback_moment(s)
        moments.append(_repair(m, s, by_beat.get(s["number"]), log))

    # footage is capped, and the strongest cases win: the hook first, then what a camera filmed best
    cap = max(1, round(cfg.get("max_footage_share", 0.35) * len(moments)))
    foot = [i for i, m in enumerate(moments) if m.form == "footage"]
    if len(foot) > cap:
        def rank(i):
            b = by_beat.get(moments[i].scene_number)
            return (i != 0, getattr(b, "role", "") not in FILM_ROLES, not getattr(b, "concrete", False), i)
        for i in sorted(foot, key=rank)[cap:]:
            moments[i].form = "badge"
            moments[i].footage_query = ""
            log.append(f"piece {moments[i].scene_number}: too much footage, drawn as a badge instead")
    # the same filmed subject three times is repetition: keep the first (hook) and the last, draw the ones between
    byfoot: dict[str, list[int]] = {}
    for i, m in enumerate(moments):
        if m.form == "footage":
            byfoot.setdefault(" ".join(m.labels).lower(), []).append(i)
    for key, idxs in byfoot.items():
        for i in idxs[1:-1]:
            mo = moments[i]
            mo.form, mo.footage_query = "badge", ""
            log.append(f"piece {mo.scene_number}: '{key}' is already filmed twice, drawn instead")
    dur = {s["number"]: float(s.get("duration_sec", 0)) for s in data["scenes"]}
    for m in moments:
        if dur.get(m.scene_number, 0) > 3.6 and m.form in ("badge", "data", "title", "footage") and not m.carry:
            log.append(f"piece {m.scene_number}: holds ONE picture for {dur[m.scene_number]:.1f}s (planner: give long "
                       f"pieces a picture that develops)")
    titles = [i for i, m in enumerate(moments) if m.form == "title"]
    for i in titles[2:]:
        moments[i].form = "badge"
        log.append(f"piece {moments[i].scene_number}: too many title cards, now a badge")
    # the same pair of pictures twice in a row says nothing new
    for a, b in zip(moments, moments[1:]):
        if a.icons and a.icons == b.icons and b.form not in ("footage", "data") and not b.carry:
            fresh = [pick_icon(lab, "bulb") for lab in b.labels]
            if fresh != b.icons:
                b.icons = fresh
            log.append(f"piece {b.scene_number}: same icons as the piece before")
    # three or more single badges in a row is a slideshow of icons: chain them into one growing picture
    run = 0
    for i, m in enumerate(moments):
        run = run + 1 if (m.form == "badge" and not m.carry) else 0
        if run >= 3 and moments[i - 1].form in FLOW_FORMS:
            m.builds_on_previous = True
            log.append(f"piece {m.scene_number}: third single icon in a row, chained onto the picture before")
    _build_up(moments, data, log)
    if moments and moments[0].form == "title":
        moments[0].form = "badge"
        log.append("piece 1: the hook is never a title card")
    return moments, log


# ---------------------------------------------------------------------------------------------------- the handover

def moment_spec(m: Moment) -> dict | None:
    """The graphic spec for a moment, in the shape the renderer already knows. None for data (the existing graphics
    designer fills the numbers, with the number guard)."""
    base = {"scene_number": m.scene_number, "headline": "", "subline": "", "number_start": 0.0, "number_end": 0.0,
            "prefix": "", "suffix": "", "bullets": [], "labels": [], "values": [], "items2": [], "icon": "none",
            "layout": "none", "items": [], "icons": [], "carry": m.carry}
    if m.form == "data":
        return None
    if m.form == "title":
        return {**base, "template": "title_card", "headline": m.labels[0]}
    if m.form == "footage":   # shown as a clean clip with a pill label; if no clip is found it becomes the badge
        return {**base, "template": "broll", "headline": m.labels[0], "icon": m.icons[0], "items": list(m.labels),
                "icons": list(m.icons)}
    if m.form == "timeline":      # marks as big words, the event under each; order is the order spoken
        n = len(m.labels)
        return {**base, "template": "timeline", "items": list(m.labels), "items2": list(m.labels),
                "labels": [r or lab for lab, r in zip(m.labels, m.roles + [""] * n)], "values": [float(i) for i in range(n)]}
    if m.form in TEXT_FORMS:
        spec = {**base, "template": m.form, "items": list(m.labels), "icons": list(m.roles)}
        if m.form == "panel":
            spec["items"] = list(m.labels)
            spec["items2"] = [lab for lab, r in zip(m.labels, m.roles) if r == "hot"]
            spec["icons"] = []
        return spec
    if len(m.labels) > 3 and m.form in FLOW_FORMS:     # a built-up chain of four or five boxes
        return {**base, "template": "diagram", "layout": "flow", "items": list(m.labels), "icons": list(m.icons)}
    layout = {"badge": "none", "transfer": "arrow", "together": "plus", "versus": "versus", "steps": "arrow"}[m.form]
    return {**base, "template": "icon_row", "layout": layout, "items": list(m.labels), "icons": list(m.icons)}


def footage_pieces(moments: list[Moment]) -> set[int]:
    return {m.scene_number for m in moments if m.form == "footage"}


def backdrop_requests(moments: list[Moment], groups: list[dict], fallback) -> tuple[list[dict], list]:
    """Which parts need a clip behind them, and what to search for, straight from the plan."""
    from ..graph.video_models import ClipRequest, ScoutPlan
    wanted = {m.scene_number: m for m in moments if m.form == "footage"}
    chosen, reqs = [], []
    for g in groups:
        qs = [wanted[s["number"]].footage_query for s in g["scenes"] if s["number"] in wanted
              and wanted[s["number"]].footage_query]
        if not any(s["number"] in wanted for s in g["scenes"]):
            continue
        qs = list(dict.fromkeys(qs)) or []
        qs += [q for q in fallback(g["scenes"][0].get("location", "")) if q not in qs]
        chosen.append(g)
        reqs.append(ClipRequest(scene_number=g["id"], queries=qs[:3], is_abstract=not qs))
    return chosen, ScoutPlan(scenes=reqs)


def stats(moments: list[Moment], data: dict) -> dict:
    n = len(moments) or 1
    forms: dict[str, int] = {}
    for m in moments:
        forms[m.form] = forms.get(m.form, 0) + 1
    dur = {s["number"]: s["duration_sec"] for s in data["scenes"]}
    total = sum(dur.values()) or 1.0
    foot = sum(dur.get(m.scene_number, 0) for m in moments if m.form == "footage")
    pairs = {tuple(m.icons) for m in moments if m.icons}
    return {"pieces": len(moments), "forms": forms, "footage_share": round(foot / total, 2),
            "distinct_icon_sets": len(pairs), "title_cards": forms.get("title", 0)}


def render_markdown(plan: VideoPlan, moments: list[Moment], data: dict, log: list[str], topic: str) -> str:
    ideas = {}
    for p in plan.parts:
        ideas[p.part] = p.idea
    by = {s["number"]: s for s in data["scenes"]}
    st = stats(moments, data)
    lines = [f"# Video plan: {topic}", "",
             f"{st['pieces']} pieces, footage {st['footage_share']:.0%} of the time, forms {st['forms']}, "
             f"{st['distinct_icon_sets']} different icon sets.", "",
             "Read this before the video is drawn. Change `video_plan.json` (or delete it to plan again) if a picture "
             "is wrong.", ""]
    cur = None
    for g in _groups(data):
        lines += ["", f"## Part {g['id']}: {g['scenes'][0].get('title', '')}", f"Idea: {ideas.get(g['id'], '')}", "",
                  "| piece | time | narration | form | shows | why |", "|---|---|---|---|---|---|"]
        for s in g["scenes"]:
            m = next((x for x in moments if x.scene_number == s["number"]), None)
            if not m:
                continue
            if m.form in TEXT_FORMS:
                shows = " / ".join(f"\"{lab}\"" + (f" [{r}]" if r else "") for lab, r in zip(m.labels, m.roles))
            else:
                shows = " + ".join(f"{lab} [{ic}]" + (f" (image: {q})" if q else "")
                                   for lab, ic, q in zip(m.labels, m.icons, (m.images + [""] * 9)[:len(m.labels)])) \
                    or "numbers from the sentence"
            if m.carry:
                shows += f"  (builds on the {m.carry} before)"
            if m.footage_query:
                shows += f" | search: {m.footage_query}"
            lines.append(f"| {s['number']} | {s['start_sec']:.1f}s | {s['narration']} | {m.form} | {shows} | {m.why} |")
    if plan.missing_visuals:
        lines += ["", "## Pictures the planner wanted but the engine cannot draw yet", ""] + [f"- {x}" for x in plan.missing_visuals]
    if log:
        lines += ["", "## Repairs made by the checks", ""] + [f"- {x}" for x in log]
    return "\n".join(lines) + "\n"