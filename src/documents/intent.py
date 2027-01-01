"""Recognize direct requests to produce a file."""

import re

_REQUEST = re.compile(
    r"^(?:please\s+)?(?:(?:can|could|would|will) you\s+)?(?:please\s+)?"
    r"(?:create|make|give|send|export|convert|turn|present|put|generate|prepare|write|download|save)\b"
)
_FORMAT = re.compile(r"\b(pdf|docx|word|xlsx|excel|spreadsheet|csv|markdown|md)\b")
_ALIASES = {"word": "docx", "excel": "xlsx", "spreadsheet": "xlsx", "markdown": "md"}


def requested_format(message: str) -> str | None:
    text = " ".join(message.casefold().split())
    if not _REQUEST.match(text):
        return None
    format_match = _FORMAT.search(text)
    if format_match:
        word = format_match[1]
        return _ALIASES.get(word, word)
    if re.search(r"\bdocument\b", text):
        return "docx"
    if re.search(r"\b(?:file|artifact|download|downloadable)\b", text):
        return "pdf"
    return None
