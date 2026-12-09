"""Spot strong claims about the user that their own facts don't support."""

import re

CLAIM_TERMS = (
    "led", "lead", "leader", "leadership", "owned", "owner", "ownership",
    "managed", "management", "spearheaded", "headed", "directed", "architected",
    "independent", "independently", "expert", "expertise", "senior", "mentored",
    "supervised", "pioneered", "drove", "award", "awarded", "promoted",
    "strategic", "end-to-end",
)


def unsupported_terms(text: str, allowed_text: str) -> list[str]:
    """Claim words used in `text` that never appear in `allowed_text`."""
    lowered = (text or "").lower()
    allowed = (allowed_text or "").lower()
    found = []
    for term in CLAIM_TERMS:
        pattern = rf"(?<![\w-]){re.escape(term)}(?![\w-])"
        if re.search(pattern, lowered) and not re.search(pattern, allowed):
            found.append(term)
    return found