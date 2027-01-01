"""Recognize direct requests to produce a file."""

import re

_REQUEST = re.compile(
    r"^(?:(?:hey|hi|thanks),\s*)?(?:please\s+)?"
    r"(?:i\s+(?:would like|want|need)\b|(?:can|could|may) i (?:get|have)\b|"
    r"(?:(?:can|could|would|will) you\s+)?(?:please\s+)?"
    r"(?:create|make|give|send|export|convert|turn|present|put|generate|prepare|write|format|save)\b)"
)
_INSTRUCTIONS = re.compile(r"\b(?:to (?:upload|download)|(?:the )?steps to|help with)\b")
_FORMAT = re.compile(r"\b(pdf|docx|word|pptx?|powerpoint|slides|presentation|xlsx|excel|spreadsheet|csv|markdown|md)\b")
_ALIASES = {
    "word": "docx", "excel": "xlsx", "spreadsheet": "xlsx", "markdown": "md",
    "ppt": "pptx", "slides": "pptx", "powerpoint": "pptx", "presentation": "pptx",
}


def requested_format(message: str) -> str | None:
    for sentence in re.split(r"(?<=[.!?])\s+", " ".join(message.casefold().split())):
        if not _REQUEST.match(sentence) or _INSTRUCTIONS.search(sentence):
            continue
        if format_match := _FORMAT.search(sentence):
            word = format_match[1]
            return _ALIASES.get(word, word)
        if re.search(r"\b(?:document|file|artifact|download|downloadable)\b", sentence):
            return "pdf"
    return None
