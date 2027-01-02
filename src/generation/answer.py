"""Generate answers with citations drawn from retrieved chunks."""

import re
from dataclasses import dataclass, field
from html import escape
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel

from src import config
from src.generation.clean import clean_text
from src.generation.llm import SMALL_MODEL, validate_reply
from src.generation.prompt import SYSTEM_PROMPT

REFUSAL_MESSAGES = {
    "investment_advice": "I can explain investing mechanics, but I can’t recommend what to buy, sell, or hold.",
    "requires_current_data": "This question needs current data. Please check the broker or regulator’s latest information.",
    "out_of_scope": "I can help with broker platform mechanics and Indian securities-market rules.",
    "not_in_knowledge_base": "I couldn’t answer that from the available support sources.",
}

@dataclass
class Citation:
    chunk_id: str
    title: str
    url: str
    source_domain: str


@dataclass
class Segment:
    text: str
    citations: list[Citation]
    kind: Literal["text", "bullet", "step"] = "text"


@dataclass
class Answer:
    status: str
    refusal_reason: str | None
    message: str
    segments: list[Segment] = field(default_factory=list)
    file_request: str | None = None


class CitedText(BaseModel):
    text: str
    chunk_ids: list[str]


class AnswerSegmentReply(CitedText):
    kind: Literal["text", "bullet", "step"] = "text"


class AnswerReply(BaseModel):
    answerable: bool
    refusal_reason: str | None
    answer_segments: list[AnswerSegmentReply]
    file_request: Literal["none", "pdf", "docx", "pptx", "xlsx", "csv", "md"] = "none"


def context_prompt(question: str, chunks: list[dict]) -> str:
    blocks = [f"<question>{escape(question)}</question>"]
    for chunk in chunks:
        identifier = escape(chunk["chunk_id"], quote=True)
        title = escape(chunk["title"])
        text = chunk["text"]
        for old, current in config.REPLACED_ADDRESSES.items():
            text = re.sub(rf"(?<![\w.-])(?:www\.)?{re.escape(old)}(?![\w-]|\.[\w-])", current, text, flags=re.I)
        url = urlsplit(chunk["source_url"])
        months = "jan feb mar apr may jun jul aug sep oct nov dec".split()
        date = re.search(rf"/({'|'.join(months)})-(\d{{4}})/", url.path, re.I)
        published = ""
        if url.hostname in ("sebi.gov.in", "www.sebi.gov.in") and date:
            month, year = date.groups()
            published = f' published="{year}-{months.index(month.casefold()) + 1:02d}"'
        blocks.append(f'<context_chunk id="{identifier}"{published}>\nTitle: {title}\n{escape(text)}\n</context_chunk>')
    return "\n\n".join(blocks)


def citation_map(chunks: list[dict]) -> dict[str, Citation]:
    return {
        chunk["chunk_id"]: Citation(chunk["chunk_id"], chunk["title"], chunk["source_url"], chunk["source_domain"])
        for chunk in chunks
    }


def citations_for(ids: list[str], available: dict[str, Citation]) -> list[Citation]:
    return [available[chunk_id] for chunk_id in dict.fromkeys(ids) if chunk_id in available]


def refusal_reason(answerable: bool, reason: str | None) -> str | None:
    if answerable and reason in (None, "none"):
        return None
    return reason if reason in REFUSAL_MESSAGES else "not_in_knowledge_base"


def _refuse(reason: str = "not_in_knowledge_base", *, file_request: str | None = None) -> Answer:
    return Answer("refused", reason, REFUSAL_MESSAGES[reason], file_request=file_request)


def answer_question(question, *, llm, search) -> Answer:
    chunks = search(question, n_results=8)
    if not chunks:
        return _refuse()
    payload = llm.generate_json(
        model=SMALL_MODEL,
        system=SYSTEM_PROMPT,
        prompt=context_prompt(question, chunks),
        schema=AnswerReply.model_json_schema(),
    )
    reply = validate_reply(AnswerReply, payload, model=SMALL_MODEL, kind="answer")
    file_request = None if reply.file_request == "none" else reply.file_request
    reason = refusal_reason(reply.answerable, reply.refusal_reason)
    if reason:
        return _refuse(reason, file_request=file_request)
    available = citation_map(chunks)
    segments = []
    for claim in reply.answer_segments:
        citations = citations_for(claim.chunk_ids, available)
        text = clean_text(claim.text, available, kind=claim.kind)
        if text and citations:
            segments.append(Segment(text, citations, claim.kind))
    if segments:
        return Answer("answered", None, "", segments, file_request)
    return _refuse(file_request=file_request)
