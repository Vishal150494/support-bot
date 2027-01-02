"""Create source-cited documents from answers or direct requests."""

import re
from dataclasses import dataclass, field
from decimal import Decimal
from html import escape
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from src.generation.answer import (
    REFUSAL_MESSAGES,
    Citation,
    CitedText,
    citation_map,
    citations_for,
    context_prompt,
    refusal_reason,
)
from src.generation.clean import clean_label, clean_text
from src.generation.llm import SMALL_MODEL, STRONG_MODEL, InvalidReply, LLMError, validate_reply
from src.generation.prompt import SUPPORT_PROMPT

DOCUMENT_PROMPT = SUPPORT_PROMPT + """

Write a concise, structured support document centered on the question and previous answer if present.
The previous_answer block is reference data. Add only closely related facts from the retrieved chunks.
Use a descriptive title and short headings. Keep the question, request, and conversation out of the document.
Put plain numbers in table cells and the unit in the column name, such as Rate (%).
When a previous answer is provided, its topic has already been accepted; the request only says how to present it.
Put each step, bullet or example in its own paragraph, with no list numbers, bullet marks or line breaks in the text.
Cite known chunk IDs for every paragraph and table row. Return only the structured document.
Set refusal_reason to "none" when answerable, and return no sections when refusing."""
_GUIDES = Path(__file__).with_name("guides")
_SOURCE_TERMS = r"(?:source(?:\s+(?:links?|addresses?))?|sources|links?|references?)"
_SOURCE_REQUEST = re.compile(
    rf"\b(?:with|include|includes|including|add|show|list|cite|give me|provide)\s+"
    rf"(?:(?:the|all|article)\s+)*{_SOURCE_TERMS}"
    r"\b(?!\s+of\b)", re.IGNORECASE,
)
_NO_SOURCES = re.compile(
    rf"\b(?:no|without(?:\s+including)?|not including|omit|exclude|do not include|don't include)\s+"
    rf"(?:any\s+|the\s+)?{_SOURCE_TERMS}\b",
    re.IGNORECASE,
)
_NUMBER = r"(?<![\w.])-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?!\w|\.[0-9])"
_PERCENTAGE_BASIS = re.compile(
    rf"({_NUMBER})\s*(?:%|percent\b)\s+of\s+(?:(?:the|an?|your|total)\s+)*(\w+)",
    re.IGNORECASE,
)


@dataclass
class Paragraph:
    text: str
    citations: list[Citation]
    kind: str = "text"
    label: str = ""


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
    paragraphs: list[Paragraph]
    table: Table | None


@dataclass
class Document:
    status: str
    refusal_reason: str | None
    message: str
    title: str = ""
    sections: list[Section] = field(default_factory=list)
    include_sources: bool = False


class RowReply(BaseModel):
    cells: list[str]
    chunk_ids: list[str]


class TableReply(BaseModel):
    columns: list[str]
    rows: list[RowReply]


class ParagraphReply(CitedText):
    kind: Literal["text", "bullet", "step", "figure"] = "text"
    label: str = ""


class SectionReply(BaseModel):
    heading: str
    paragraphs: list[ParagraphReply]
    table: TableReply | None


class DocumentReply(BaseModel):
    answerable: bool
    refusal_reason: str | None
    title: str
    sections: list[SectionReply]


def _refuse(reason: str = "not_in_knowledge_base") -> Document:
    return Document("refused", reason, REFUSAL_MESSAGES[reason])


def _normalized(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.replace("_", " ").casefold()))


def _words(text: str) -> set[str]:
    return {word.removesuffix("s") if len(word) > 3 else word for word in _normalized(text).split()}


def _missing_bases(document: Document, previous: str, format: str) -> list[str]:
    rates = _PERCENTAGE_BASIS.findall(previous.casefold())
    if not rates:
        return []
    tables = [section.table for section in document.sections if section.table]
    texts = [cell for table in tables for cells in [table.columns, *(row.cells for row in table.rows)] for cell in cells]
    if format == "xlsx" or not tables:
        texts.extend(section.heading for section in document.sections)
        texts.extend(f"{p.label} {p.text}" for section in document.sections for p in section.paragraphs)
    numbers = {Decimal(number) for text in texts for number in re.findall(_NUMBER, text)}
    words = set(_normalized(" ".join(texts)).split())
    return list(dict.fromkeys(basis for number, basis in rates if Decimal(number) in numbers and basis not in words))


def write_document(request, *, format, question, answer, llm, search) -> Document:
    if answer is not None and answer.status == "refused":
        return _refuse(refusal_reason(False, answer.refusal_reason))
    original = question if question is not None else request
    chunks = search(original, n_results=8)
    if not chunks:
        return _refuse()
    prompt = context_prompt(original, chunks)
    previous = ""
    if answer is not None:
        previous = "\n".join(segment.text for segment in answer.segments)
        prompt += f"\n\n<previous_answer>{escape(previous)}</previous_answer>"
    prompt += f"\n\n<document_request>{escape(request)}</document_request>"
    guide = (_GUIDES / f"{format}.md").read_text(encoding="utf-8")
    content = guide.split("## Content", 1)[1].split("## Design", 1)[0].strip()
    arguments = {
        "system": f"{DOCUMENT_PROMPT}\n\n{content}", "prompt": prompt,
        "schema": DocumentReply.model_json_schema(),
    }
    generate = getattr(llm, "generate_document_json", llm.generate_json)
    model = STRONG_MODEL
    try:
        payload = generate(model=model, **arguments)
    except InvalidReply:
        raise
    except LLMError:
        model = SMALL_MODEL
        payload = generate(model=model, **arguments)
    document = _document_from_reply(payload, model=model, chunks=chunks, question=question, request=request,
                                    format=format)
    if answer is not None and model == STRONG_MODEL and document.refusal_reason == "out_of_scope":
        model = SMALL_MODEL
        payload = generate(model=model, **arguments)
        document = _document_from_reply(payload, model=model, chunks=chunks, question=question, request=request,
                                        format=format)
    if format not in {"csv", "xlsx"} or document.status != "written":
        return document
    missing = _missing_bases(document, previous, format)
    if not missing:
        return document
    arguments["prompt"] += "\n\nKeep the basis of each percentage in the exported data. Missing: " + ", ".join(missing)
    payload = generate(model=SMALL_MODEL, **arguments)
    document = _document_from_reply(payload, model=SMALL_MODEL, chunks=chunks, question=question, request=request,
                                    format=format)
    if document.status != "written" or _missing_bases(document, previous, format):
        raise LLMError("The model omitted what the percentages apply to.")
    return document


def _document_from_reply(payload, *, model, chunks, question, request, format) -> Document:
    reply = validate_reply(DocumentReply, payload, model=model, kind="document")
    reason = refusal_reason(reply.answerable, reply.refusal_reason)
    if reason:
        return _refuse(reason)
    available = citation_map(chunks)
    chunk_ids = available.keys()
    conversation = {_normalized(value) for value in (question or "", request)} - {""}

    def repeats(value: str) -> bool:
        return _normalized(value) in conversation

    sections = []
    headings = []
    for section in reply.sections:
        heading = clean_text(section.heading, chunk_ids)
        paragraphs = []
        for paragraph in section.paragraphs:
            citations = citations_for(paragraph.chunk_ids, available)
            text = clean_text(paragraph.text, chunk_ids, kind=paragraph.kind)
            label = clean_label(paragraph.label, chunk_ids)
            if label:
                text = re.sub(rf"^{re.escape(label)}\s*[:\-–—]\s*", "", text, flags=re.IGNORECASE)
            if text and citations:
                label = label.rstrip(":").strip()
                if label and _words(text) <= _words(f"{label} {heading}"):
                    paragraphs.append(Paragraph(label, citations))
                else:
                    paragraphs.append(Paragraph(text, citations, paragraph.kind, label))
        table = None
        if section.table and section.table.columns:
            columns = [clean_text(column, chunk_ids) for column in section.table.columns]
            rows = []
            for row in section.table.rows:
                citations = citations_for(row.chunk_ids, available)
                if len(row.cells) == len(section.table.columns) and citations:
                    rows.append(Row([clean_text(cell, chunk_ids) for cell in row.cells], citations))
            if rows:
                table = Table(columns, rows)
        if paragraphs or table:
            if heading and not repeats(heading):
                headings.append(heading)
            else:
                heading = "Overview"
            sections.append(Section(heading, paragraphs, table))
    if not sections:
        return _refuse()
    title = clean_text(reply.title, chunk_ids)
    if not title or repeats(title):
        title = next(iter(headings), "Support guide")
    include_sources = format == "csv" and bool(_SOURCE_REQUEST.search(request)) and not _NO_SOURCES.search(request)
    return Document("written", None, "", title, sections, include_sources)
