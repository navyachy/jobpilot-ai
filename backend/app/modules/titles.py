"""Job-title matching that tolerates common variants (Admin/Administration, Sr/Senior, plurals)."""

from app.modules.jobs import normalize_text

VARIANTS = {
    "admin": "administration",
    "administrative": "administration",
    "administrator": "administration",
    "mgr": "manager",
    "sr": "senior",
    "snr": "senior",
    "jr": "junior",
    "asst": "assistant",
    "exec": "executive",
    "engg": "engineer",
    "dev": "developer",
    "hr": "human resources",
    "qa": "quality assurance",
    "ops": "operations",
    "mktg": "marketing",
    "acct": "accountant",
    "acctg": "accounting",
}
STOPWORDS = {"and", "the", "for", "with", "of", "in", "at", "to", "a", "an"}


def _singular(word: str) -> str:
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def canonical_tokens(text: str) -> list[str]:
    tokens = []
    for word in normalize_text(text).split():
        for part in VARIANTS.get(word, word).split():
            part = _singular(part)
            if part not in STOPWORDS:
                tokens.append(part)
    return tokens


def title_matches(title: str, query: str) -> bool:
    """Every meaningful word of the search (or a known variant) must be in the title."""
    wanted = [t for t in canonical_tokens(query) if len(t) > 1]
    have = set(canonical_tokens(title))
    return bool(wanted) and all(t in have for t in wanted)


def expand_query(query: str) -> str:
    """'Admin Head' -> 'administration head', for broader keyword searches."""
    return " ".join(canonical_tokens(query)) or query