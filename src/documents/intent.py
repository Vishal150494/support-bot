"""Recognize direct requests to produce a file."""

import re

_LEAD_IN = r"^(?:(?:hey|hi|hello|thanks|okay|ok|great),\s*)?(?:please\s+)?"
_PREVIOUS = r"(?:this|that|it|these|(?:the )?(?:answer|response|figures|table|above))\b"
_REQUEST = re.compile(
    _LEAD_IN + r"(?:(?:can|could|would|will) you\s+)?(?:please\s+)?"
    r"(?:(?:create|make|give|send|export|convert|turn|present|put|generate|prepare|write|format|save|share)\b"
    rf"|download\s+{_PREVIOUS})"
)
_FOLLOW_UP = re.compile(
    _LEAD_IN + r"(?:i (?:would like|want|need)|i['’]d like|(?:can|could|may) (?:i|we) (?:get|have))"
    rf"\s+(?:to (?:get|have|receive)\s+)?{_PREVIOUS}"
)
_INSTRUCTIONS = re.compile(r"\b(?:to (?:upload|download)|(?:or|and) (?:upload|submit)|steps to|help with)\b")
_FORMAT = re.compile(r"\b(pdf|docx|word|pptx?|powerpoint|slides|presentation|xlsx|excel|spreadsheet|csv|markdown|md)\b")
_ALIASES = {
    "word": "docx", "excel": "xlsx", "spreadsheet": "xlsx", "markdown": "md",
    "ppt": "pptx", "slides": "pptx", "powerpoint": "pptx", "presentation": "pptx",
}


def requested_format(message: str) -> str | None:
    for sentence in re.split(r"(?<=[.!?])\s+", " ".join(message.casefold().split())):
        if _INSTRUCTIONS.search(sentence) or not (_REQUEST.match(sentence) or _FOLLOW_UP.match(sentence)):
            continue
        if format_match := _FORMAT.search(sentence):
            word = format_match[1]
            return _ALIASES.get(word, word)
        if re.search(r"\b(?:document|file|artifact|download|downloadable)\b", sentence):
            return "pdf"
    return None
