import re
from typing import Union


def format_citation(chunk_or_doc: Union[dict, str], section: str | None = None) -> str:
    """Format a chunk dict (or doc + section pair) into an inline citation label."""
    if isinstance(chunk_or_doc, dict):
        return f"[{chunk_or_doc['document']} — {chunk_or_doc['section']}]"
    return f"[{chunk_or_doc} — {section or 'General'}]"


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
    """
    Detect policy conflicts when:
    1. A dated addendum is retrieved alongside a base policy doc, OR
    2. RP-01 (standard restocking fee) co-occurs with RP-02 / DI-01 / AT-01 overrides.
    """
    if not chunks:
        return False

    has_addendum = any(ch.get("is_addendum") for ch in chunks)
    has_other = any(not ch.get("is_addendum") for ch in chunks)
    if has_addendum and has_other:
        return True

    codes = {ch.get("section_code") for ch in chunks}
    if "RP-01" in codes and (codes & {"RP-02", "DI-01", "AT-01"}):
        return True

    return False


def resolve_conflict_note(chunks: list[dict]) -> str | None:
    """Return an explicit, deterministic precedence explanation when policies conflict."""
    if not detect_conflict(chunks):
        return None

    docs = {ch.get("document") for ch in chunks}
    codes = {ch.get("section_code") for ch in chunks}
    notes = []

    if "policy_addendum_2026-12-15.md" in docs:
        notes.append(
            "ADD-01 (effective 2026-12-15) takes precedence over RP-01/RT-01 for Electronics delivered on or after "
            "2026-12-15 (14-day window; 15% fee after day 7 if opened and non-defective) "
            "[policy_addendum_2026-12-15.md — ADD-01: Electronics Return Window Update (Effective 2026-12-15)]. "
            "Defective items and Enterprise tier accounts remain exempt [refund_policy.md — RP-02: Exceptions]."
        )
    if "RP-01" in codes and (codes & {"RP-02", "DI-01"}):
        notes.append(
            "RP-02 / DI-01 override the standard RP-01 15% restocking fee for defective/damaged items "
            "(100% refund + shipping, 0% fee) [damaged_item_policy.md — DI-01: Damaged or Defective Claims]."
        )
    if "RP-01" in codes and "AT-01" in codes:
        notes.append(
            "AT-01 tier rules override standard RP-01 defaults: Plus pays 10% (1,000 bps) after 14 days; "
            "Enterprise has a 45-day window and 0% restocking fee [account_tier_rules.md — AT-01: Customer tiers]."
        )

    return " ".join(notes) if notes else "Conflicting policy clauses detected; newer addendum and explicit exceptions take precedence."


def verify_grounding(
    response_text: str,
    chunks: list[dict],
    citations: list[str],
    extra_evidence: str = "",
) -> dict:
    """
    Stretch feature: active grounding verifier that checks BOTH:
    1. Every inline [document.md — section] citation matches retrieved chunks/allowed citations.
    2. Every percentage, day count, or bps claim in the response matches retrieved evidence or
       verified backend calculation context (extra_evidence).
    Returns {grounded, blocked, score, checked_claims, unverified_claims, fabricated_citations, citation_count}.
    """
    if not response_text:
        return {
            "grounded": True,
            "blocked": False,
            "score": 1.0,
            "checked_claims": [],
            "unverified_claims": [],
            "fabricated_citations": [],
            "citation_count": len(citations),
        }

    # 1. Verify inline citations inside response_text
    allowed_docs = {c.get("document", "").lower() for c in chunks if c.get("document")}
    for cit in citations:
        m = re.match(r"^\[([^\s—\]]+)", cit.strip())
        if m:
            allowed_docs.add(m.group(1).lower())

    inline_cits = re.findall(r"\[([a-zA-Z0-9_\-]+\.md)\s*[—\-]\s*([^\]]+)\]", response_text)
    fabricated_citations = [
        f"[{doc} — {sec.strip()}]"
        for doc, sec in inline_cits
        if doc.lower() not in allowed_docs
    ]

    # 2. Verify numeric policy claims (percentages, day windows, bps)
    corpus = " ".join(
        [
            " ".join(f"{c.get('content', '')} {c.get('section', '')} {c.get('effective_date', '')}" for c in chunks),
            " ".join(citations),
            extra_evidence or "",
        ]
    ).lower()

    response_nums = set(
        re.findall(r"\b\d+%(?!\w)|\b\d+[\s-]?day(?:s)?\b|\b\d[\d,]*\s*bps\b", response_text.lower())
    )

    def _num_supported(claim: str) -> bool:
        norm = claim.replace("-", " ").strip()
        if norm in corpus or claim in corpus:
            return True
        # Match singular/plural "7 day" <-> "7 days"
        if norm.endswith("days") and norm[:-1] in corpus:
            return True
        if norm.endswith("day") and f"{norm}s" in corpus:
            return True
        # 0% or 100% can match standard waiver/full refund wording when chunks exist
        if norm == "0%" and ("0%" in corpus or "exempt" in corpus or "waived" in corpus):
            return True
        # Match bps formatted with/without comma (e.g. 1500 bps <-> 1,500 bps)
        if "bps" in norm:
            digits = re.sub(r"[^0-9]", "", norm)
            corpus_digits = re.sub(r"(\d),(\d)", r"\1\2", corpus)
            if f"{digits} bps" in corpus_digits:
                return True
        return False

    unverified = sorted(n for n in response_nums if not _num_supported(n))
    total_checks = max(len(response_nums) + len(inline_cits), 1)
    failures = len(unverified) + len(fabricated_citations)
    grounded_ratio = max(0.0, round(1.0 - (failures / total_checks), 2))
    blocked = len(fabricated_citations) > 0 or len(unverified) > 0

    return {
        "grounded": not blocked and (len(citations) > 0 or len(response_nums) == 0),
        "blocked": blocked,
        "score": grounded_ratio,
        "checked_claims": sorted(response_nums),
        "unverified_claims": unverified,
        "fabricated_citations": fabricated_citations,
        "citation_count": len(citations),
    }
