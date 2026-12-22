"""Does the picture say what the narrator says?

The graphics designer is a language model, and it sometimes invents labels ("Token Weight A", "Random Output")
or picks a layout that does not suit the sentence (a "choose" picture for a sentence that chooses nothing).
These checks run in plain code, cost no model request, and repair the spec:

  * every label must be grounded in this scene's own narration (its words, or words that share their stem)
  * invented enumerators (A, B, C / 1, 2, 3) are removed
  * compare / pick are kept only when the narration actually contrasts or chooses
  * if too little is left, the layout is simplified (flow, then bullets, then a plain title card)
"""
import re

from ..motion.icons import NAMES as _NEW

ICON_NAMES = tuple(_NEW) + ("person", "gear", "check", "data", "tree")

STOP = set("""a an the of in on at to for with and or is are be it this that from by as into over under then
them they its their each every one two how what when which while does do did can will would such more less
very also not""".split())
CONTRAST = ("while", "whereas", "but", "versus", "vs", "instead", "rather", "than", "unlike", "compared",
            "difference", "differ", "both", "not", "contrast", "however", "diminish", "weaker", "stronger")
NEGATIVE = {"harm", "harmful", "damage", "toxic", "risk", "danger", "dangerous", "fail", "failure", "loss", "lose",
            "death", "disease", "illness", "poison", "threat", "ban", "banned", "problem", "wrong", "worse"}
CHOICE = ("choose", "chooses", "choosing", "select", "selects", "pick", "picks", "among", "between",
          "either", "filter", "only", "best", "keep")


def toks(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in STOP and len(w) > 1]


def _same(a: str, b: str) -> bool:
    if a == b:
        return True
    return len(a) >= 5 and len(b) >= 5 and a[:5] == b[:5]   # model/models, accelerate/acceleration


def grounded(label: str, narration_toks: list[str]) -> bool:
    t = toks(label)
    if not t:
        return False
    hits = sum(1 for x in t if any(_same(x, n) for n in narration_toks))
    return hits >= max(1, (len(t) + 1) // 2)


def _strip_enum(label: str) -> str | None:
    """'Token Weight A' -> None (an invented enumerator); anything else is returned unchanged."""
    if re.search(r"(?:\s|^)(?:[A-Za-z]|\d{1,2})$", label.strip()) and len(label.split()) > 1:
        return None
    return label


def _clean(labels: list[str], narration_toks: list[str], notes: list[str]) -> list[str]:
    out, seen = [], set()
    for lab in labels:
        if not lab:
            continue
        if _strip_enum(lab) is None:
            notes.append(f"dropped invented label '{lab}'")
            continue
        if not grounded(lab, narration_toks):
            notes.append(f"dropped label not in the narration: '{lab}'")
            continue
        if lab.lower() in seen:
            continue
        seen.add(lab.lower())
        out.append(lab)
    return out


def fit_spec(spec: dict, narration: str, title: str = "") -> tuple[dict, list[str]]:
    """Repair one graphic spec in place. Returns (spec, notes)."""
    notes: list[str] = []
    tpl = spec.get("template")
    nt = toks(narration + " " + title)
    words = set(re.findall(r"[a-z]+", narration.lower()))

    if tpl == "bullet_reveal":
        keep = _clean(spec.get("bullets") or [], nt, notes)
        if len(keep) < 2:
            notes.append("too few grounded bullets: now a title card")
            spec["template"], spec["bullets"] = "title_card", []
            spec["subline"] = spec.get("subline") or ""
        else:
            spec["bullets"] = keep
        return spec, notes

    if tpl == "icon_row":
        items = _clean(spec.get("items") or [], nt, notes)[:3]
        if not items:
            notes.append("icon_row had no grounded labels: now a title card")
            spec.update(template="title_card", items=[], icons=[], layout="none",
                        headline=spec.get("headline") or title)
            return spec, notes
        if spec.get("layout") == "versus" and not (words & set(CONTRAST)):
            spec["layout"] = "arrow"   # 'versus' only when the narrator really sets two things against each other
            notes.append("'versus' does not suit this sentence: now an arrow")
        known = set(ICON_NAMES)
        spec["icons"] = [(i if i in known else "") for i in (spec.get("icons") or [])][:len(items)]
        spec["items"] = items
        return spec, notes

    if tpl != "diagram":
        return spec, notes

    lay = spec.get("layout", "none")
    items = _clean(spec.get("items") or [], nt, notes)
    items2 = _clean(spec.get("items2") or [], nt, notes)
    head = (spec.get("headline") or "").strip().lower()
    if lay != "pick":  # the same words twice in one picture say nothing: drop the repeats
        items2 = [x for x in items2 if x.lower() not in {i.lower() for i in items}]
    items = [x for x in items if x.lower() != head] if len(items) > 2 else items
    if spec.get("icon") == "check" and words & NEGATIVE:
        spec["icon"] = "none"   # a tick next to cracking, harm or risk would say the opposite of the narration

    if lay == "pick":
        items2 = [x for x in items2 if x in items]
        if not (words & set(CHOICE)) or len(items) < 3 or not items2:
            notes.append("'pick' does not suit this sentence: simplified")
            lay, items, items2 = "flow", items, []
    if lay == "compare":
        if not (words & set(CONTRAST)) or len(items) < 2 or len(items2) < 2:
            notes.append("'compare' does not suit this sentence: simplified")
            lay, items = "flow", items + items2
            items2 = []
    if lay in ("fan_in", "fan_out"):
        if len(items) < 2 or not items2:
            notes.append(f"'{lay}' lost its source or result: simplified")
            lay, items, items2 = "flow", items + items2, []
    if lay == "flow" and len(items) < 2:
        notes.append("too few grounded steps: now a title card")
        spec["template"] = "title_card"
        spec["headline"] = spec.get("headline") or title
        spec["items"], spec["items2"], spec["layout"] = [], [], "none"
        return spec, notes

    spec["layout"], spec["items"], spec["items2"] = lay, items, items2
    return spec, notes