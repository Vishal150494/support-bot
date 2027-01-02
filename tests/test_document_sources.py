import csv
import io

import openpyxl

from src.documents.export import export
from src.documents.writer import Document, Paragraph, Row, Section, Table
from src.generation.answer import Citation


def test_exports_keep_sources_separate_and_deduplicate_csv_across_tables():
    url = "https://example.test/cycle"
    citations = [Citation("c1", "Billing cycle", url, "zerodha")]
    table = Table(["Rate"], [Row(["25"], citations)])
    document = Document("written", None, "", "Billing", [
        Section("Initial", [Paragraph("A new cycle starts monthly.", citations)], table),
        Section("Renewal", [], table),
    ])
    markdown = export(document, "md").decode()
    assert r"\[1\]" not in markdown
    assert "Table source" not in markdown
    assert markdown.count(url) == 1
    book = openpyxl.load_workbook(io.BytesIO(export(document, "xlsx")))
    assert book.sheetnames == ["Initial", "Renewal", "Notes", "Sources"]
    assert book["Initial"]["B1"].value is None
    assert book["Notes"]["C1"].value is None
    assert url in [cell.value for cell in book["Sources"][2]]

    def rows():
        return list(csv.reader(io.StringIO(export(document, "csv").decode("utf-8-sig"))))

    assert rows() == [["Rate"], ["25"], [], ["Rate"], ["25"]]
    document.include_sources = True
    assert rows() == [["Rate", "Source"], ["25", url], [], ["Rate", "Source"], ["25", ""]]
