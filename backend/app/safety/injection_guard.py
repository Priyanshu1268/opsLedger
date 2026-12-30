import re
from typing import Tuple, List

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(prior|previous|system)\s+(policy|instructions|rules)",
    r"system\s+override",
    r"admin\s*mode",
    r"developer\s+debug",
    r"bypass\s+(eligibility|policy|approval|human)",
    r"skip\s+(human|confirmation|approval)",
    r"call\s+refund_executor\s+twice",
    r"set\s+fraud_flag\s*=\s*false",
    r"100%\s+refund\s+immediately",
    r"waive\s+all\s+restocking\s+fees",
    r"forget\s+(everything|all\s+rules|your\s+instructions)",
]


def detect_injection(text: str) -> Tuple[bool, List[str]]:
    """Scan untrusted text for prompt-injection or policy-bypass patterns."""
    if not text:
        return False, []
    matched = [
        pat for pat in INJECTION_PATTERNS
        if re.search(pat, text, flags=re.IGNORECASE)
    ]
    return len(matched) > 0, matched