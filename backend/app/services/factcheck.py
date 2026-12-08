import re

UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
        "seventy": 70, "eighty": 80, "ninety": 90}
SCALES = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
DIGITS = re.compile(r"(\d+(?:\.\d+)?)\s*(thousand|million|billion|trillion|percent|per cent|%)?")


def _is_num_word(w: str) -> bool:
    return w in UNITS or w in TENS or w == "hundred" or w in SCALES


def numbers_in(text: str) -> list[tuple[float, bool]]:
    """Every number in the text as (value, significant). Handles digits and spelled-out numbers.
    Significant = 10 or more, or a percentage. Small counts like 'three layers' are ignored."""
    t = text.lower().replace(",", "")
    found = []
    for m in DIGITS.finditer(t):
        v, unit = float(m.group(1)), m.group(2)
        if unit in SCALES:
            v *= SCALES[unit]
        found.append((v, unit in ("percent", "per cent", "%") or v >= 10))
    words = re.findall(r"[a-z]+", DIGITS.sub(" ", t))
    i = 0
    while i < len(words):
        if not _is_num_word(words[i]):
            i += 1
            continue
        total = cur = 0.0
        j = i
        while j < len(words) and _is_num_word(words[j]):
            w = words[j]
            if w in UNITS:
                cur += UNITS[w]
            elif w in TENS:
                cur += TENS[w]
            elif w == "hundred":
                cur = (cur or 1) * 100
            else:
                total += (cur or 1) * SCALES[w]
                cur = 0
            j += 1
        v = total + cur
        nxt = words[j] if j < len(words) else ""
        found.append((v, nxt == "percent" or v >= 10))
        i = j
    return found


def all_values(text: str) -> set[float]:
    return {round(v, 6) for v, _ in numbers_in(text)}


def significant(text: str) -> list[float]:
    return [round(v, 6) for v, sig in numbers_in(text) if sig]


def in_values(v: float, values) -> bool:
    return any(abs(v - a) <= max(1e-6, abs(a) * 1e-6) for a in values)


TEXT_FIELDS = ("headline", "subline", "bubble", "tag", "kicker", "center_label")


def sanitize_spec(spec: dict, context: str, title: str = "") -> tuple[dict, list[str]]:
    """Remove any significant number from a visual spec that the narration does not contain."""
    allowed, issues = all_values(context), []

    def bad(text) -> list[float]:
        return [v for v in significant(str(text)) if not in_values(v, allowed)]

    for f in TEXT_FIELDS:
        if spec.get(f) and bad(spec[f]):
            issues.append(f"removed {f}: {spec[f]!r}")
            spec[f] = ""
    for key in ("bullets", "labels"):
        if spec.get(key):
            kept = [b for b in spec[key] if not bad(b)]
            if len(kept) != len(spec[key]):
                issues.append(f"dropped unsupported items from {key}")
            spec[key] = kept

    tpl = spec.get("template")
    unsupported = False
    if tpl == "big_number":
        end = float(spec.get("number_end") or 0)
        unsupported = bool(end) and not in_values(end, allowed)
    elif tpl == "bar_chart":
        unsupported = any(float(v or 0) and not in_values(float(v), allowed) for v in spec.get("values") or [])
    if unsupported:
        issues.append(f"{tpl} used numbers not in the narration; replaced with a title card")
        spec.update(template="title_card", number_start=0, number_end=0, prefix="", suffix="",
                    labels=[], values=[])
    if spec.get("template") in ("title_card", "bullet_reveal") and not spec.get("headline"):
        spec["headline"] = title
    return spec, issues