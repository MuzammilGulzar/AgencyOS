import re
from collections import Counter
from typing import List, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from ..core.llm import get_llm, text_of
from ..services.factcheck import all_values, in_values, significant
from ..services.scriptcheck import sentences, stems

CHUNK_WORDS = 350
HARD_KINDS = {"statistic", "date", "name"}
REPAIR_PARTLY = HARD_KINDS | {"comparison", "mechanism", "definition"}


class Claim(BaseModel):
    text: str = Field(..., description="One checkable statement from the script, close to its wording")
    kind: Literal["statistic", "date", "name", "definition", "mechanism", "comparison",
                  "interpretation", "analogy"]


class ClaimList(BaseModel):
    claims: List[Claim]


class Verdict(BaseModel):
    index: int
    status: Literal["supported", "partly_supported", "unsupported", "contradicted", "common_knowledge"]
    source_ids: List[str]
    note: str


class VerdictList(BaseModel):
    verdicts: List[Verdict]


EXTRACT = (
    "You are a fact-checker. List every checkable statement in the narration: statistics, dates, "
    "names, definitions, mechanisms and comparisons. Also list analogies and interpretations, "
    "labelled as such. Quote or closely paraphrase each one and split compound sentences into "
    "separate claims. Never skip a number, date or name. A sentence that is an illustration ('for example', "
    "'imagine', 'picture', 'think of', 'like a ...') is kind analogy, not a fact."
)
CHECK = (
    "You verify claims against the numbered sources only. For each claim return its index, a status "
    "and the source ids. supported = a source states it or clearly implies it. partly_supported = a "
    "source supports only part of it (say which part in the note). unsupported = no source says it. "
    "contradicted = a source says otherwise. common_knowledge = a universally known, non-numeric "
    "statement that needs no source. Numbers, dates and names are never common_knowledge: they need a "
    "source that matches exactly. Judge only by the sources provided."
)


def chunks(script: str, size: int = CHUNK_WORDS) -> list[str]:
    sentences, out, cur, n = re.split(r"(?<=[.!?])\s+", script.strip()), [], [], 0
    for s in sentences:
        cur.append(s)
        n += len(s.split())
        if n >= size:
            out.append(" ".join(cur))
            cur, n = [], 0
    if cur:
        out.append(" ".join(cur))
    return out


def pick_sources(text: str, sources: list[dict], k: int = 6) -> list[dict]:
    words = set(re.findall(r"[a-z]{4,}", text.lower()))

    def score(s):
        return len(words & set(re.findall(r"[a-z]{4,}", (s["title"] + " " + s["text"]).lower())))

    return sorted(sources, key=score, reverse=True)[:k]


def check_chunk(chunk: str, sources: list[dict]) -> list[dict]:
    claims = get_llm().with_structured_output(ClaimList).invoke(
        [SystemMessage(content=EXTRACT), HumanMessage(content=chunk)]).claims
    if not claims:
        return []
    blob = "\n\n".join(f"[{s['id']}] {s['title']}\n{s['text'][:2500]}" for s in pick_sources(chunk, sources))
    numbered = "\n".join(f"{i}. ({c.kind}) {c.text}" for i, c in enumerate(claims))
    verdicts = get_llm().with_structured_output(VerdictList).invoke([
        SystemMessage(content=CHECK),
        HumanMessage(content=f"Sources:\n{blob}\n\nClaims:\n{numbered}"),
    ]).verdicts
    by_idx = {v.index: v for v in verdicts}
    source_values = all_values(" ".join(s["text"] for s in sources))
    out = []
    for i, c in enumerate(claims):
        v = by_idx.get(i)
        status, note, ids = (v.status, v.note, v.source_ids) if v else ("unsupported", "no verdict returned", [])
        missing = [x for x in significant(c.text) if not in_values(x, source_values)]
        if missing and status != "contradicted":  # code check overrides the model
            status, note = "unsupported", f"number(s) {missing} not found in any source"
        out.append({"text": c.text, "kind": c.kind, "status": status, "source_ids": ids, "note": note})
    return out


def is_bad(c: dict) -> bool:
    if c["kind"] == "analogy":
        return False   # an illustration explains a fact, it does not state one; the writer must frame it as one
    if c["status"] in ("unsupported", "contradicted"):
        return True
    if c["status"] == "partly_supported":
        return c["kind"] in REPAIR_PARTLY  # e.g. "far better" when the source only says "better"
    return c["kind"] in HARD_KINDS and c["status"] not in ("supported", "common_knowledge")


def repair_script(script: str, bad: list[dict]) -> str:
    listing = "\n".join(f"- {c['text']}  [{c['status']}: {c['note']}]" for c in bad)
    return text_of(get_llm().invoke([
        SystemMessage(content=(
            "You edit a narration script for factual accuracy. Fix ONLY the listed problem claims: remove "
            "them, or soften them into wording the sources support. Keep every other sentence exactly as "
            "written. Keep the variety of sentence lengths and the overall length within 10 percent. "
            "Return only the full corrected script as plain text, no commentary.")),
        HumanMessage(content=f"Script:\n{script}\n\nProblem claims:\n{listing}"),
    ]))


def drop_unsupported(script: str, bad: list[dict]) -> tuple[str, list[dict]]:
    """Cut the sentences that still carry an unsupported claim. Removing a sentence cannot add a new claim, so
    nothing needs re-checking. Returns the shorter script and the claims that were dropped."""
    sents = sentences(script)
    drop, dropped = set(), []
    for c in bad:
        cs = set(stems(c["text"]))
        if not cs:
            continue
        best = max(range(len(sents)), key=lambda i: len(cs & set(stems(sents[i]))) / len(cs))
        if len(cs & set(stems(sents[best]))) / len(cs) >= 0.5 and best != 0:   # never cut the hook
            drop.add(best)
            dropped.append(c)
    if not drop or len(sents) - len(drop) < 6:   # keep it whole rather than leave a stub; the report says so
        return script, []
    return " ".join(x for i, x in enumerate(sents) if i not in drop), dropped


def verify_script(script: str, research: dict, max_repairs: int = 1):
    sources, repaired = research["sources"], False
    for round_no in range(max_repairs + 1):
        claims = []
        for ch in chunks(script):
            claims += check_chunk(ch, sources)
        bad = [c for c in claims if is_bad(c)]
        if not bad or round_no == max_repairs:
            break
        script, repaired = repair_script(script, bad), True
    dropped = []
    if bad:   # the repair pass did not remove everything: do not publish what the sources do not support
        script, dropped = drop_unsupported(script, bad)
        if dropped:
            claims = [c for c in claims if c not in dropped]
            bad = [c for c in bad if c not in dropped]
            repaired = True
    report = {"claims": claims, "counts": dict(Counter(c["status"] for c in claims)),
              "blocked": bad, "repaired": repaired, "dropped": dropped}
    return script, report


def fact_check_markdown(report: dict) -> str:
    counts = ", ".join(f"{k} {v}" for k, v in sorted(report["counts"].items()))
    lines = ["## Fact check", f"{len(report['claims'])} claims checked: {counts}"]
    if report["repaired"]:
        lines.append("The script was revised automatically to remove or soften unsupported claims.")
    if report.get("dropped"):
        lines.append(f"{len(report['dropped'])} sentence(s) were cut because no source supports them:")
        lines += [f"- {c['text']}" for c in report["dropped"]]
    flagged = report["blocked"] or [c for c in report["claims"] if c["status"] == "partly_supported"]
    if flagged:
        lines += ["", "Review before publishing:"]
        lines += [f"- ({c['status']}) {c['text']}: {c['note']}" for c in flagged]
    return "\n".join(lines)