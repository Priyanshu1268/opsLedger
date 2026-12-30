def format_citation(chunk: dict) -> str:
    """Format a single chunk into an inline citation string."""
    return f"[{chunk['document']} — {chunk['section']}]"


def format_citations_list(chunks: list[dict]) -> list[str]:
    """Return deduplicated, ordered citation labels for retrieved chunks."""
    seen = set()
    citations = []
    for ch in chunks:
        label = format_citation(ch)
        if label not in seen:
            seen.add(label)
            citations.append(label)
    return citations


def detect_conflict(chunks: list[dict]) -> bool:
    """Flag when a dated addendum is retrieved alongside another policy doc."""
    has_addendum = any(ch.get("is_addendum") for ch in chunks)
    has_other = any(not ch.get("is_addendum") for ch in chunks)
    return has_addendum and has_other