from .arxiv_search import arxiv_search
from .search import web_search
from .wikipedia import wiki_summary


def gather_sources(topic: str) -> str:
    items = [("web", r) for r in web_search(topic)]
    wiki = wiki_summary(topic)
    if wiki:
        items.append(("wikipedia", wiki))
    items += [("arxiv", r) for r in arxiv_search(topic)]
    return "\n\n".join(
        f"[{src}] {r['title']} ({r['url']})\n{r['snippet']}" for src, r in items
    )