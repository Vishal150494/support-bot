import json
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from src.ingestion import clean, parse_sebi_pdfs, scrape_sebi


@pytest.mark.parametrize("title", [
    "FAQs for members of Commodity Derivatives Exchanges",
    "FAQs on Settlement Regulations, 2026",
    "FAQs on Settlement Scheme, 2020",
    "User Manual for Settlement Helpdesk Facility",
])
def test_sebi_excludes_reviewer_titles_for_discovery_and_saved_records(title):
    assert scrape_sebi._match_category(title) is None
    record = {"source_domain": "sebi", "title": title, "text": "A test document containing more than fifty characters for cleaning."}
    assert clean.clean_record(record) is None


def test_extract_keeps_only_outside_text_and_table_rows(monkeypatch):
    outside = {"x0": 20, "x1": 50, "top": 10, "bottom": 20}
    inside = {"x0": 20, "x1": 50, "top": 60, "bottom": 70}
    table = SimpleNamespace(bbox=(0, 50, 100, 90), extract=lambda: [["Fund", "Fee"], ["Blue", "10"]])
    page = SimpleNamespace(
        find_tables=lambda: [table],
        extract_text=lambda: "Intro\nFund Fee\nBlue 10",
        extract_tables=lambda: [table.extract()],
        filter=lambda keep: SimpleNamespace(
            extract_text=lambda: "\n".join(
                text for char, text in [(outside, "Intro"), (inside, "Blue 10")] if keep(char)
            )
        ),
    )
    monkeypatch.setattr(parse_sebi_pdfs.pdfplumber, "open", lambda _: nullcontext(SimpleNamespace(pages=[page])))
    assert parse_sebi_pdfs.extract_text("example.pdf") == "Intro\n\nFund | Fee\nBlue | 10"


def test_manifest_uses_link_titles_and_skips_noninvestor_pdfs(tmp_path, monkeypatch):
    html = """
        <a href="/investors.pdf">Mutual Fund FAQs for Investors</a>
        <a href="/intermediaries.pdf">Mutual Fund Intermediaries: General FAQs</a>
        <a href="/members.pdf">FAQs for Stock Exchange Members</a>
        <a href="/applicants.pdf">General FAQs for Settlement Applicants</a>
    """
    response = SimpleNamespace(text=html, raise_for_status=lambda: None)
    monkeypatch.setattr(scrape_sebi.requests, "get", lambda *args, **kwargs: response)
    monkeypatch.setattr(scrape_sebi, "robots_for", lambda *args: SimpleNamespace(can_fetch=lambda *args: True))
    monkeypatch.setattr(scrape_sebi.time, "sleep", lambda _: None)
    monkeypatch.setattr(scrape_sebi, "download_pdf", lambda url, path: path.touch() is None)
    manifest = tmp_path / "manifest.jsonl"
    monkeypatch.setattr(scrape_sebi, "MANIFEST_PATH", manifest)
    monkeypatch.setattr(scrape_sebi, "PDF_DIR", tmp_path)
    scrape_sebi.run()
    records = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines()]
    assert [(r["filename"], r["title"]) for r in records] == [
        ("investors.pdf", "Mutual Fund FAQs for Investors")
    ]
    assert records[0]["fetched_at"].endswith("+00:00")

    (tmp_path / "old-faq.pdf").touch()
    records.append({"filename": "old-faq.pdf", "source_url": "https://example.test", "source_category": "test"})
    manifest.write_text("\n".join(json.dumps(record) for record in records), encoding="utf-8")
    monkeypatch.setattr(parse_sebi_pdfs, "MANIFEST_PATH", manifest)
    monkeypatch.setattr(parse_sebi_pdfs, "PDF_DIR", tmp_path)
    monkeypatch.setattr(parse_sebi_pdfs, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(parse_sebi_pdfs, "extract_text", lambda _: "Example document")
    parse_sebi_pdfs.run()
    output = (tmp_path / "sebi_parsed.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["title"] for line in output] == ["Mutual Fund FAQs for Investors", "Old Faq"]
    assert json.loads(output[0])["fetched_at"] == records[0]["fetched_at"]
