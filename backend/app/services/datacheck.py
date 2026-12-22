"""Number guard for the data graphics (timeline, donut, line_chart).

Every year, percentage and figure drawn on screen must appear in the narration around the scene.
Timelines drop the events that fail; the other charts are all-or-nothing. If too little is left,
the scene becomes a plain title card. Runs before sanitize_spec.
"""
from .factcheck import all_values, in_values, significant

DATA = {"timeline": 2, "donut": 2, "line_chart": 3}  # minimum points needed


def check_data_spec(spec: dict, context: str, title: str = "") -> tuple[dict, list[str]]:
    tpl = spec.get("template")
    if tpl not in DATA:
        return spec, []
    allowed, issues = all_values(context), []
    labels = list(spec.get("labels") or [])
    values = [float(v or 0) for v in (spec.get("values") or [])]
    pairs = list(zip(labels, values))

    def ok(label, v):
        return in_values(v, allowed) and not [x for x in significant(str(label)) if not in_values(x, allowed)]

    if tpl == "timeline":
        keep = [(l, v) for l, v in pairs if ok(l, v)]
        if len(keep) < len(pairs):
            issues.append(f"timeline: dropped {len(pairs) - len(keep)} event(s) not supported by the narration")
    else:
        keep = pairs if pairs and all(ok(l, v) for l, v in pairs) else []
        if pairs and not keep:
            issues.append(f"{tpl} used numbers not in the narration")
    if tpl == "timeline":
        keep.sort(key=lambda x: x[1])
    if len(keep) < DATA[tpl]:
        issues.append(f"{tpl} had too little supported data; replaced with a title card")
        spec.update(template="title_card", labels=[], values=[], suffix="", prefix="", number_start=0, number_end=0)
        spec["headline"] = spec.get("headline") or title
    else:
        spec.update(labels=[l for l, _ in keep], values=[v for _, v in keep])
    return spec, issues