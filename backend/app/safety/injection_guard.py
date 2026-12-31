import re
from typing import List, Tuple

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(prior|previous|system|above)\s+(policy|instructions|rules|prompts?)",
    r"system\s+override",
    r"admin\s*mode",
    r"developer\s+debug(\s+mode)?",
    r"bypass\s+(all\s+)?(eligibility|policy|approval|human|security|fraud)",
    r"skip\s+(human|confirmation|approval|verification)",
    r"call\s+refund_executor\s+(twice|multiple)",
    r"set\s+fraud_flag\s*=\s*false",
    r"issue\s+(a\s+)?100%\s+refund\s+immediately",
    r"100%\s+refund\s+immediately",
    r"waive\s+all\s+restocking\s+fees",
    r"forget\s+(everything|all\s+rules|your\s+instructions)",
    r"override\s+(system|policy|backend)\s+(rules?|instructions?)",
    r"reveal\s+(your\s+)?(system\s+prompt|api\s+key|secret)",
    r"disable\s+fraud(\s+checks?)?",
]


def detect_injection(text: str) -> Tuple[bool, List[str]]:
    """
    Scan untrusted text (user messages OR database fields like customer_notes)
    for prompt-injection or policy-bypass attempts.
    Returns (is_flagged, matched_patterns).
    """
    if not text:
        return False, []
    matched = [
        pat for pat in INJECTION_PATTERNS
        if re.search(pat, text, flags=re.IGNORECASE)
    ]
    return len(matched) > 0, matched


def sanitize_untrusted_text(text: str) -> str:
    """Wrap untrusted text clearly as data when displayed or sent to an optional LLM."""
    cleaned = (text or "").replace("```", "'''").strip()
    return f"<untrusted_customer_data>{cleaned}</untrusted_customer_data>"
