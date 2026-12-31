import re
from pathlib import Path
from app.config import DOCUMENTS_DIR

POLICY_METADATA: dict[str, dict] = {
    "account_tier_rules.md": {
        "doc_id": "AT-01",
        "title": "Customer Account Tier Rules",
        "category": "Accounts & Tiers",
        "effective_date": "2026-01-01",
        "version": "1.2",
        "is_addendum": False,
        "supersedes_doc": None,
        "conflicts_with": ["refund_policy.md"],
    },
    "damaged_item_policy.md": {
        "doc_id": "DI-01",
        "title": "Damaged & Defective Item Policy",
        "category": "Returns & Damages",
        "effective_date": "2026-01-01",
        "version": "1.1",
        "is_addendum": False,
        "supersedes_doc": "refund_policy.md (RP-01 restocking fee for defective items)",
        "conflicts_with": ["refund_policy.md"],
    },
    "fraud_escalation.md": {
        "doc_id": "FR-01",
        "title": "Fraud Detection & Escalation Policy",
        "category": "Security & Risk",
        "effective_date": "2026-01-01",
        "version": "2.0",
        "is_addendum": False,
        "supersedes_doc": None,
        "conflicts_with": [],
    },
    "payment_policy.md": {
        "doc_id": "PM-01",
        "title": "Payment & Refund Disbursement Policy",
        "category": "Payments",
        "effective_date": "2026-01-01",
        "version": "1.3",
        "is_addendum": False,
        "supersedes_doc": None,
        "conflicts_with": [],
    },
    "policy_addendum_2026-12-15.md": {
        "doc_id": "ADD-01",
        "title": "Electronics Return Window Addendum",
        "category": "Addendum",
        "effective_date": "2026-12-15",
        "version": "1.0",
        "is_addendum": True,
        "supersedes_doc": "refund_policy.md (RP-01), returns_policy.md (RT-01) — Electronics >= 2026-12-15",
        "conflicts_with": ["refund_policy.md", "returns_policy.md"],
    },
    "refund_policy.md": {
        "doc_id": "RP-01",
        "title": "Standard Refund Policy & Exceptions",
        "category": "Refunds",
        "effective_date": "2026-01-01",
        "version": "2.1",
        "is_addendum": False,
        "supersedes_doc": None,
        "conflicts_with": ["policy_addendum_2026-12-15.md", "account_tier_rules.md", "damaged_item_policy.md"],
    },
    "regional_exceptions.md": {
        "doc_id": "RE-01",
        "title": "Regional Regulatory Exceptions",
        "category": "Compliance",
        "effective_date": "2026-01-01",
        "version": "1.0",
        "is_addendum": False,
        "supersedes_doc": None,
        "conflicts_with": ["refund_policy.md"],
    },
    "returns_policy.md": {
        "doc_id": "RT-01",
        "title": "General Return Eligibility Policy",
        "category": "Returns & Damages",
        "effective_date": "2026-01-01",
        "version": "1.1",
        "is_addendum": False,
        "supersedes_doc": None,
        "conflicts_with": ["policy_addendum_2026-12-15.md"],
    },
    "shipping_policy.md": {
        "doc_id": "SH-01",
        "title": "Shipping & Order Cancellation Policy",
        "category": "Shipping",
        "effective_date": "2026-01-01",
        "version": "1.4",
        "is_addendum": False,
        "supersedes_doc": None,
        "conflicts_with": [],
    },
    "warranty_policy.md": {
        "doc_id": "WA-01",
        "title": "Electronics Limited Warranty Policy",
        "category": "Warranty",
        "effective_date": "2026-01-01",
        "version": "1.0",
        "is_addendum": False,
        "supersedes_doc": None,
        "conflicts_with": [],
    },
}


def clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_into_chunks(text: str, filename: str) -> list[dict]:
    text = clean_text(text)
    meta = POLICY_METADATA.get(filename, {})
    is_addendum = meta.get("is_addendum", "addendum" in filename.lower())
    effective_date = meta.get("effective_date", "2026-01-01")
    category = meta.get("category", "General")
    version = meta.get("version", "1.0")
    supersedes_doc = meta.get("supersedes_doc")

    sections = re.split(r"(?m)^(#{1,3}\s+.+)$", text)
    chunks = []
    current_heading = "General"

    for part in sections:
        part = part.strip()
        if not part:
            continue
        if re.match(r"^#{1,3}\s+", part):
            current_heading = re.sub(r"^#{1,3}\s+", "", part).strip()
        else:
            code_match = re.match(r"^([A-Z]+-\d+):", current_heading)
            section_code = code_match.group(1) if code_match else meta.get("doc_id", "POL")
            chunks.append({
                "document": filename,
                "doc_id": meta.get("doc_id", section_code),
                "section": current_heading,
                "section_code": section_code,
                "content": part,
                "category": category,
                "effective_date": effective_date,
                "version": version,
                "is_addendum": is_addendum,
                "supersedes_doc": supersedes_doc,
                "superseded": bool(
                    filename in ("refund_policy.md", "returns_policy.md")
                    and section_code in ("RP-01", "RT-01")
                ),
            })

    if not chunks and text:
        chunks.append({
            "document": filename,
            "doc_id": meta.get("doc_id", "POL"),
            "section": "General",
            "section_code": meta.get("doc_id", "POL"),
            "content": text,
            "category": category,
            "effective_date": effective_date,
            "version": version,
            "is_addendum": is_addendum,
            "supersedes_doc": supersedes_doc,
            "superseded": False,
        })
    return chunks


def load_all_documents() -> list[dict]:
    """Load full policy documents with structured metadata and sections."""
    docs = []
    if not DOCUMENTS_DIR.exists():
        return docs

    for path in sorted(DOCUMENTS_DIR.glob("*.md")):
        raw = clean_text(path.read_text(encoding="utf-8"))
        meta = POLICY_METADATA.get(path.name, {})
        sections = split_into_chunks(raw, path.name)
        docs.append({
            "doc_id": meta.get("doc_id", path.stem.upper()),
            "filename": path.name,
            "title": meta.get("title", path.stem.replace("_", " ").title()),
            "category": meta.get("category", "General"),
            "effective_date": meta.get("effective_date", "2026-01-01"),
            "version": meta.get("version", "1.0"),
            "is_addendum": meta.get("is_addendum", "addendum" in path.name.lower()),
            "supersedes_doc": meta.get("supersedes_doc"),
            "conflicts_with": meta.get("conflicts_with", []),
            "content": raw,
            "sections": sections,
        })
    return docs


def load_all_chunks() -> list[dict]:
    all_chunks = []
    if not DOCUMENTS_DIR.exists():
        return all_chunks

    for path in sorted(DOCUMENTS_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        all_chunks.extend(split_into_chunks(text, path.name))
    return all_chunks


# Backwards-compatible alias for legacy scripts
load_policy_documents = load_all_chunks


if __name__ == "__main__":
    chunks = load_all_chunks()
    print(f"Policy ingestion successful! Total chunks: {len(chunks)}")
    for ch in chunks:
        print(f"  [{ch['document']} — {ch['section']}] (eff {ch['effective_date']})")
