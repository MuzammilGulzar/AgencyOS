import wikipediaapi

_wiki = wikipediaapi.Wikipedia(user_agent="blog-writing-agent/0.1", language="en")


def wiki_summary(query: str, max_chars: int = 1500) -> dict | None:
    try:
        page = _wiki.page(query)
        if not page.exists():
            return None
        return {"title": page.title, "url": page.fullurl, "snippet": page.summary[:max_chars]}
    except Exception:
        return None