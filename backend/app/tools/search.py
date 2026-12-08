from ddgs import DDGS


def web_search(query: str, max_results: int = 5) -> list[dict]:
    try:
        results = DDGS().text(query, max_results=max_results)
    except Exception as e:
        print(f"          web search failed for {query!r}: {type(e).__name__}: {str(e)[:100]}")
        return []
    return [
        {"title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", "")}
        for r in results
    ]