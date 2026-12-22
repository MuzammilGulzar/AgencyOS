import concurrent.futures as cf
from typing import List

import requests
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from ..core.llm import get_llm, text_of
from ..tools.arxiv_search import arxiv_search
from ..tools.search import web_search

WIKI_API = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "agency-video-pipeline/0.1 (personal research project)"}
MAX_TEXT, MAX_KEPT = 6000, 8
WEB_NEEDED_BELOW, WEB_MAX_QUERIES = 4, 2  # use the web only when Wikipedia gave fewer than 4 pages, and at most 2 queries
WEB_TIMEOUT, WEB_MAX_FAILS = 12, 2  # seconds per web call; stop trying the web after this many failures


class ResearchError(RuntimeError):
    pass


def _wait_for_internet(host: str = "en.wikipedia.org", limit: int = 180) -> bool:
    """Wait until the research sites can be reached. Returns False if they cannot within `limit` seconds."""
    import socket
    import time
    waited = 0
    while waited <= limit:
        try:
            socket.create_connection((host, 443), timeout=8).close()
            return True
        except OSError:
            if waited == 0:
                print("          cannot reach the research sites; waiting for the internet...", flush=True)
            time.sleep(10)
            waited += 10
    return False


class QueryPlan(BaseModel):
    queries: List[str] = Field(..., description="3-6 short search queries (2-5 words), one per key concept")
    wiki_titles: List[str] = Field(..., description="Up to 4 likely Wikipedia article titles for the key concepts")


class Keep(BaseModel):
    keep_ids: List[str] = Field(..., description="Ids of sources that directly help explain the topic accurately")


def _wiki(params: dict) -> dict:
    r = requests.get(WIKI_API, params={**params, "format": "json", "formatversion": 2},
                     headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()


def wiki_search(query: str, limit: int = 2) -> list[str]:
    data = _wiki({"action": "query", "list": "search", "srsearch": query, "srlimit": limit})
    return [h["title"] for h in data.get("query", {}).get("search", [])]


def wiki_page(title: str):
    data = _wiki({"action": "query", "prop": "extracts|info", "explaintext": 1, "redirects": 1,
                  "inprop": "url", "titles": title})
    pages = data.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing"):
        return None
    p = pages[0]
    text = (p.get("extract") or "").strip()
    if len(text) < 400:  # empty pages and disambiguation stubs
        return None
    return {"type": "encyclopedia", "title": p.get("title", title), "url": p.get("fullurl", ""),
            "text": text[:MAX_TEXT]}


def gather(plan: QueryPlan):
    sources, seen, warnings, wiki_count = [], set(), [], 0

    def add(s):
        key = (s.get("url") or s["title"]).lower()
        if key in seen or not s.get("text"):
            return False
        seen.add(key)
        s["id"] = f"S{len(sources) + 1}"
        sources.append(s)
        return True

    fails = {"web": 0}

    def safe(label, fn, *a, web=False):
        if web and fails["web"] >= WEB_MAX_FAILS:
            return None  # web search keeps failing: stop wasting minutes on it
        try:
            if not web:
                return fn(*a)
            ex = cf.ThreadPoolExecutor(max_workers=1)
            try:
                return ex.submit(fn, *a).result(timeout=WEB_TIMEOUT)
            finally:
                ex.shutdown(wait=False)  # do not wait for a stuck request
        except Exception as e:
            if web:
                fails["web"] += 1
                if fails["web"] == WEB_MAX_FAILS:
                    warnings.append("web search failed twice; skipping the web for this run")
            warnings.append(f"{label}: {type(e).__name__}: {str(e)[:120]}")
            return None

    for title in plan.wiki_titles[:4]:
        page = safe(f"wikipedia '{title}'", wiki_page, title)
        if page and add(page):
            wiki_count += 1
    web_used = 0
    for q in plan.queries[:5]:
        if wiki_count < 6:
            for t in safe(f"wikipedia search '{q}'", wiki_search, q) or []:
                page = safe(f"wikipedia '{t}'", wiki_page, t)
                if page and add(page):
                    wiki_count += 1
        if wiki_count >= WEB_NEEDED_BELOW or web_used >= WEB_MAX_QUERIES:
            continue  # the encyclopedia already covers it: no need to hit the search engines
        web_used += 1
        for r in safe(f"web '{q}'", web_search, q, 4, web=True) or []:
            add({"type": "web", "title": r["title"], "url": r["url"], "text": r["snippet"]})
        for r in safe(f"arxiv '{q}'", arxiv_search, q, 2, web=True) or []:
            add({"type": "paper", "title": r["title"], "url": r["url"], "text": r["snippet"]})
    return sources, warnings


def filter_relevant(topic: str, sources: list[dict]) -> list[dict]:
    listing = "\n".join(f"{s['id']} [{s['type']}] {s['title']}: {s['text'][:220]}" for s in sources)
    keep = get_llm().with_structured_output(Keep).invoke([
        SystemMessage(content=(
            "You select sources for a fact-based explainer video. Keep a source only if it directly "
            "helps explain the topic accurately. Drop anything off-topic, even if it shares keywords. "
            "Prefer encyclopedia and paper sources for facts. Keep at most 8.")),
        HumanMessage(content=f"Topic: {topic}\n\nSources:\n{listing}"),
    ])
    ids = set(keep.keep_ids)
    return [s for s in sources if s["id"] in ids][:MAX_KEPT]


def write_notes(topic: str, sources: list[dict]) -> str:
    blob = "\n\n".join(f"[{s['id']}] {s['title']} ({s['type']})\n{s['text'][:2500]}" for s in sources)
    return text_of(get_llm().invoke([
        SystemMessage(content=(
            "Write factual bullet notes for a video script on the topic, using ONLY the sources. "
            "Tag every bullet with its source id like [S2]. Copy numbers, dates and names exactly. "
            "Put most of the bullets on how and why the thing works, in the order a learner needs them. "
            "History, people, trademarks and ownership get at most two bullets in total. "
            "If sources disagree, say so. Do not add anything the sources do not say. At most 450 words.")),
        HumanMessage(content=f"Topic: {topic}\n\nSources:\n{blob}"),
    ]))


def build_research(topic: str) -> dict:
    plan = get_llm().with_structured_output(QueryPlan).invoke([
        SystemMessage(content=("You plan research for a fact-based explainer video. Give short search "
                               "queries and likely Wikipedia article titles that cover the key concepts.")),
        HumanMessage(content=f"Topic: {topic}"),
    ])
    if not _wait_for_internet():
        raise ResearchError("No internet connection: Wikipedia could not be reached for 3 minutes. "
                            "Reconnect and run the same command again.")
    sources, warnings = gather(plan)
    kept = filter_relevant(topic, sources) if sources else []
    if not kept:
        raise ResearchError(f"no relevant sources found for '{topic}'. Warnings: {warnings[:4]}")
    return {"topic": topic, "queries": plan.queries, "warnings": warnings, "sources": kept,
            "notes": write_notes(topic, kept)}


def sources_markdown(research: dict) -> str:
    lines = ["## Sources"]
    lines += [f"- [{s['id']}] {s['title']} ({s['type']}) {s['url']}".rstrip() for s in research["sources"]]
    return "\n".join(lines)