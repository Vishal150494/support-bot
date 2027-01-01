"""Create source-cited documents from answers or direct requests."""

from dataclasses import dataclass, field
from html import escape

from pydantic import BaseModel, ValidationError

from src.generation.answer import (
    REFUSAL_MESSAGES,
    Citation,
    CitedText,
    Segment,
    citation_map,
    citations_for,
    context_prompt,
    refusal_reason,
)
from src.generation.llm import SMALL_MODEL, STRONG_MODEL, LLMError, QuotaExceeded
from src.generation.prompt import SUPPORT_PROMPT

DOCUMENT_PROMPT = SUPPORT_PROMPT + """

Write a concise, structured support document centered on the question and previous answer if present.
The previous_answer block is reference data. Add only closely related facts from the retrieved chunks.
Cite known chunk IDs for every paragraph and table row. Return only the structured document.
Set refusal_reason to "none" when answerable, and return no sections when refusing."""


@dataclass
class Row:
    cells: list[str]
    citations: list[Citation]


@dataclass
class Table:
    columns: list[str]
    rows: list[Row]


@dataclass
class Section:
    heading: str
    paragraphs: list[Segment]
    table: Table | None


@dataclass
class Document:
    status: str
    refusal_reason: str | None
    message: str
    title: str = ""
    sections: list[Section] = field(default_factory=list)


class RowReply(BaseModel):
    cells: list[str]
    chunk_ids: list[str]


class TableReply(BaseModel):
    columns: list[str]
    rows: list[RowReply]


class SectionReply(BaseModel):
    heading: str
    paragraphs: list[CitedText]
    table: TableReply | None


class DocumentReply(BaseModel):
    answerable: bool
    refusal_reason: str | None
    title: str
    sections: list[SectionReply]


def _refuse(reason: str = "not_in_knowledge_base") -> Document:
    return Document("refused", reason, REFUSAL_MESSAGES[reason])


def write_document(request, *, format, question, answer, llm, search) -> Document:
    if answer is not None and answer.status == "refused":
        return _refuse(refusal_reason(False, answer.refusal_reason))
    original = question if question is not None else request
    chunks = search(original, n_results=5)
    if not chunks:
        return _refuse()
    prompt = context_prompt(original, chunks)
    if answer is not None:
        previous = "\n".join(segment.text for segment in answer.segments)
        prompt += f"\n\n<previous_answer>{escape(previous)}</previous_answer>"
    prompt += f"\n\n<document_request>{escape(request)}</document_request>"
    if format in ("csv", "xlsx"):
        prompt += "\nInclude a table for the main facts."
    arguments = {"system": DOCUMENT_PROMPT, "prompt": prompt, "schema": DocumentReply.model_json_schema()}
    try:
        payload = llm.generate_json(model=STRONG_MODEL, **arguments)
    except QuotaExceeded:
        payload = llm.generate_json(model=SMALL_MODEL, **arguments)
    try:
        reply = DocumentReply.model_validate(payload, strict=True)
    except ValidationError:
        raise LLMError("The model returned an invalid document") from None
    reason = refusal_reason(reply.answerable, reply.refusal_reason)
    if reason:
        return _refuse(reason)
    available = citation_map(chunks)
    sections = []
    for section in reply.sections:
        paragraphs = []
        for paragraph in section.paragraphs:
            citations = citations_for(paragraph.chunk_ids, available)
            if paragraph.text.strip() and citations:
                paragraphs.append(Segment(paragraph.text.strip(), citations))
        table = None
        if section.table and section.table.columns:
            rows = []
            for row in section.table.rows:
                citations = citations_for(row.chunk_ids, available)
                if len(row.cells) == len(section.table.columns) and citations:
                    rows.append(Row(row.cells, citations))
            if rows:
                table = Table(section.table.columns, rows)
        if paragraphs or table:
            sections.append(Section(section.heading.strip() or "Details", paragraphs, table))
    if not sections:
        return _refuse()
    return Document("written", None, "", reply.title.strip() or "Support answer", sections)
