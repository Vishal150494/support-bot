"""Render support documents as PDF, Word, Excel, CSV, or Markdown."""

import csv
import io
import re
from html import escape
from pathlib import Path

from docx import Document as WordDocument
from fpdf import FPDF, FontFace
from openpyxl import Workbook

from src.documents.writer import Document

_FONT = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "DejaVuSans.ttf"
_CONTROLS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def _sources(citations) -> str:
    return "\n".join(dict.fromkeys(citation.url for citation in citations))


def _text(value: str) -> str:
    return _CONTROLS.sub("", value)


def _safe_cell(value: str) -> str:
    value = _text(value)
    significant = value.lstrip()
    if value.startswith(("\t", "\r")) or (
        significant.startswith(("=", "+", "-", "@")) and not _NUMBER.fullmatch(significant)
    ):
        return "'" + value
    return value


def _spreadsheet_rows(document: Document):
    width = max((len(section.table.columns) for section in document.sections if section.table), default=1)
    yield ["Section", "Kind", "Sources", "Text / first cell", *[f"Cell {i}" for i in range(2, width + 1)]]
    yield [document.title, "Title"]
    for section in document.sections:
        for paragraph in section.paragraphs:
            yield [section.heading, "Paragraph", _sources(paragraph.citations), paragraph.text]
        if section.table:
            yield [section.heading, "Table columns", "", *section.table.columns]
            for row in section.table.rows:
                yield [section.heading, "Table row", _sources(row.citations), *row.cells]


def _spreadsheet(document: Document, format: str) -> bytes:
    rows = ([_safe_cell(cell) for cell in row] for row in _spreadsheet_rows(document))
    if format == "csv":
        text = io.StringIO(newline="")
        csv.writer(text).writerows(rows)
        return text.getvalue().encode("utf-8-sig")
    book = Workbook()
    sheet = book.active
    sheet.title = "Support answer"
    for row in rows:
        sheet.append(row)
    stream = io.BytesIO()
    book.save(stream)
    return stream.getvalue()


def _table_rows(table):
    yield [*table.columns, "Sources"]
    for row in table.rows:
        yield [*row.cells, _sources(row.citations)]


def _word(document: Document) -> bytes:
    word = WordDocument()
    word.add_heading(_text(document.title), 0)
    for section in document.sections:
        word.add_heading(_text(section.heading), 1)
        for paragraph in section.paragraphs:
            word.add_paragraph(_text(paragraph.text))
            word.add_paragraph(_text(_sources(paragraph.citations)))
        if section.table:
            table = word.add_table(rows=0, cols=len(section.table.columns) + 1)
            table.style = "Table Grid"
            for values in _table_rows(section.table):
                for cell, value in zip(table.add_row().cells, values):
                    cell.text = _text(value)
    stream = io.BytesIO()
    word.save(stream)
    return stream.getvalue()


def _pdf(document: Document) -> bytes:
    pdf = FPDF()
    pdf.add_font("DejaVu", fname=str(_FONT))
    pdf.add_page()

    def line(text: str, size: int = 11) -> None:
        pdf.set_font("DejaVu", size=size)
        pdf.multi_cell(0, size * 0.47, _text(text), new_x="LMARGIN", new_y="NEXT")

    line(document.title, 20)
    for section in document.sections:
        pdf.ln(4)
        line(section.heading, 14)
        for paragraph in section.paragraphs:
            line(paragraph.text)
            line(_sources(paragraph.citations), 9)
            pdf.ln(2)
        if section.table:
            pdf.set_font("DejaVu", size=10)
            with pdf.table(headings_style=FontFace(fill_color=(232, 239, 244))) as grid:
                for row in _table_rows(section.table):
                    grid.row([_text(value) for value in row])
            pdf.set_x(pdf.l_margin)
    return bytes(pdf.output())


def _md(value: str) -> str:
    escaped = escape(" ".join(_text(value).splitlines()), quote=False)
    return re.sub(r"([\\`*_\[\]#!|~])", r"\\\1", escaped)


def _markdown(document: Document) -> bytes:
    lines = [f"# {_md(document.title)}"]
    for section in document.sections:
        lines.extend(["", f"## {_md(section.heading)}", ""])
        for paragraph in section.paragraphs:
            lines.extend([_md(paragraph.text), "", f"Sources: {_md(_sources(paragraph.citations))}", ""])
        if section.table:
            for index, row in enumerate(_table_rows(section.table)):
                lines.append("| " + " | ".join(map(_md, row)) + " |")
                if index == 0:
                    lines.append("| " + " | ".join(["---"] * len(row)) + " |")
    return ("\n".join(lines) + "\n").encode("utf-8")


def export(document: Document, format: str) -> bytes:
    if format in ("csv", "xlsx"):
        return _spreadsheet(document, format)
    if format == "pdf":
        return _pdf(document)
    if format == "docx":
        return _word(document)
    if format == "md":
        return _markdown(document)
    raise ValueError("Unsupported document format")
