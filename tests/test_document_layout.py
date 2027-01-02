from io import BytesIO

from docx import Document as WordDocument

from src.documents.export import export
from src.documents.writer import Document, Row, Section, Table
from src.generation.answer import Citation


def test_word_table_gives_long_text_more_width():
    citations = [Citation("test", "Sample source", "https://example.test/source", "sebi")]
    table = Table(["Rate (%)", "Notes"], [Row(["0.1", "A condition with enough detail to wrap across lines."], citations)])
    document = Document("written", None, "", "Sample rates", [Section("Rates", [], table)])
    grid = WordDocument(BytesIO(export(document, "docx"))).tables[0]
    assert grid.rows[1].cells[1].width > grid.rows[1].cells[0].width
