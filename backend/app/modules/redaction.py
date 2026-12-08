"""Remove contact details before any text is sent to an external AI.

The stored resume keeps everything; only the copy sent to the AI is redacted.
"""

import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(r"(?i)\b(?:https?://|www\.)\S+|\b(?:linkedin\.com|github\.com)/\S*")
_PHONE_CANDIDATE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
_NAME_LINE = re.compile(r"^[A-Za-z][A-Za-z.'\- ]{1,48}$")


def _redact_phone(match: re.Match) -> str:
    digits = sum(ch.isdigit() for ch in match.group())
    # Phone numbers have 10-15 digits; date ranges like "2019 - 2021" have 8.
    return "[PHONE]" if 10 <= digits <= 15 else match.group()


def redact(text: str, known_names: list[str] | None = None) -> str:
    """Replace emails, links, phone numbers and the person's name with placeholders."""
    text = _EMAIL.sub("[EMAIL]", text)
    text = _URL.sub("[LINK]", text)
    text = _PHONE_CANDIDATE.sub(_redact_phone, text)

    for name in known_names or []:
        name = name.strip()
        if len(name) >= 3:
            text = re.sub(re.escape(name), "[NAME]", text, flags=re.IGNORECASE)

    # Resumes usually start with the person's name on its own line.
    lines = text.split("\n")
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if 2 <= len(stripped.split()) <= 4 and _NAME_LINE.match(stripped):
            lines[i] = "[NAME]"
        break
    return "\n".join(lines)