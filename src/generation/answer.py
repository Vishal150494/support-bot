"""Generate answers with citations drawn from retrieved chunks."""

from dataclasses import dataclass, field
from html import escape

from pydantic import BaseModel, ValidationError

from src.generation.llm import SMALL_MODEL, LLMError
from src.generation.prompt import SYSTEM_PROMPT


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


@dataclass
class Answer:
    status: str
    refusal_reason: str | None
    message: str
    segments: list[Segment] = field(default_factory=list)


class CitedText(BaseModel):
    text: str
    chunk_ids: list[str]


class AnswerReply(BaseModel):
    answerable: bool
    refusal_reason: str | None
    answer_segments: list[CitedText]


def context_prompt(question: str, chunks: list[dict]) -> str:
    blocks = [f"<question>{escape(question)}</question>"]
    for chunk in chunks:
        identifier = escape(chunk["chunk_id"], quote=True)
        title = escape(chunk["title"])
        text = escape(chunk["text"])
        blocks.append(f'<context_chunk id="{identifier}">\nTitle: {title}\n{text}\n</context_chunk>')
    return "\n\n".join(blocks)


def citation_map(chunks: list[dict]) -> dict[str, Citation]:
    return {
        chunk["chunk_id"]: Citation(chunk["chunk_id"], chunk["title"], chunk["source_url"], chunk["source_domain"])
        for chunk in chunks
    }


def citations_for(ids: list[str], available: dict[str, Citation]) -> list[Citation]:
    return [available[chunk_id] for chunk_id in dict.fromkeys(ids) if chunk_id in available]


def _refuse(reason: str = "not_in_knowledge_base") -> Answer:
    return Answer("refused", reason, "I couldn’t answer that from the available support sources.")


def answer_question(question, *, llm, search) -> Answer:
    chunks = search(question, n_results=5)
    if not chunks:
        return _refuse()
    payload = llm.generate_json(
        model=SMALL_MODEL,
        system=SYSTEM_PROMPT,
        prompt=context_prompt(question, chunks),
        schema=AnswerReply.model_json_schema(),
    )
    try:
        reply = AnswerReply.model_validate(payload, strict=True)
    except ValidationError:
        raise LLMError("The model returned an invalid answer") from None
    if not reply.answerable:
        return _refuse(reply.refusal_reason or "not_in_knowledge_base")
    available = citation_map(chunks)
    segments = []
    for claim in reply.answer_segments:
        citations = citations_for(claim.chunk_ids, available)
        if claim.text.strip() and citations:
            segments.append(Segment(claim.text.strip(), citations))
    return Answer("answered", None, "", segments) if segments else _refuse()
