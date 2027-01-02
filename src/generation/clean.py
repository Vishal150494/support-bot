"""Clean model-authored text before it reaches an answer or file."""

import re


def clean_text(value: str, chunk_ids=(), *, kind=None) -> str:
    value = re.sub(r"【.*?】", "", value)
    value = value.replace("**", "")
    identifiers = "|".join(re.escape(chunk_id) for chunk_id in chunk_ids)
    if identifiers:
        value = re.sub(rf"\[\s*(?:{identifiers})(?:[\s,;]+(?:{identifiers}))*\s*\]", "", value)
    for chunk_id in chunk_ids:
        identifier = re.escape(chunk_id)
        value = re.sub(
            rf"(?<![\w-])(?:\[\s*{identifier}\s*\]|\(\s*{identifier}\s*\)|"
            rf"\{{\s*{identifier}\s*\}}|<\s*{identifier}\s*>|{identifier})(?![\w-])",
            "", value,
        )
    if kind is not None:
        value = re.sub(r"^\s*(?:(?:[•▪‣⁃]\s*)|(?:[-*]\s+))+", "", value)
    if kind == "step":
        value = re.sub(r"^\s*(?:\d+[.)](?!\d)|\d+\ufe0f?\u20e3)\s*", "", value)
    value = re.sub(r"\s+([,.;:!?])", r"\1", value)
    return re.sub(r"\s{2,}", " ", value).strip()


def clean_label(value: str, chunk_ids=()) -> str:
    value = clean_text(value, chunk_ids).replace("_", " ").strip()
    if re.fullmatch(r"step\s*\d+", value, re.IGNORECASE):
        return ""
    return value[:1].upper() + value[1:]
