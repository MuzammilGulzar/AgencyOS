import arxiv


def arxiv_search(query: str, max_results: int = 3) -> list[dict]:
    try:
        search = arxiv.Search(query=query, max_results=max_results)
        return [
            {"title": r.title, "url": r.entry_id, "snippet": r.summary[:600]}
            for r in arxiv.Client().results(search)
        ]
    except Exception:
        return []