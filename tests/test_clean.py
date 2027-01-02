import json

import pytest

from src.ingestion import clean


def test_clean_preserves_distinct_source_urls_with_shared_text(tmp_path, monkeypatch):
    raw = tmp_path / "raw.jsonl"
    shared = "A common introduction. " * 12
    records = [
        {"source_url": "https://example.test/one", "text": shared + "First answer."},
        {"source_url": "https://example.test/two", "text": shared + "Second answer."},
        {"source_url": "https://example.test/alias", "text": shared + "First answer."},
    ]
    raw.write_text("".join(json.dumps(record) + "\n" for record in [*records, records[0]]), encoding="utf-8")
    monkeypatch.setattr(clean, "RAW_FILES", [raw])
    monkeypatch.setattr(clean, "OUTPUT_DIR", tmp_path)
    clean.run()
    output = (tmp_path / "cleaned.jsonl").read_text(encoding="utf-8")
    assert [json.loads(line)["source_url"] for line in output.splitlines()] == [
        record["source_url"] for record in records
    ]


@pytest.mark.parametrize("footer", [
    "Need help? Call 012 3456 7890 or create a ticket.",
    "Need help?\nCall 012 3456 7890\nor\ncreate a ticket.",
    "Need help?\nCall on 012 3456 7890 or 012 3456 7891 or\ncreate a ticket.",
    "Need help?\nCall the help desk at 012 3456 7890, 012 3456 7891 or\ncreate a ticket.",
    "Need help?\nChat with us on WhatsApp.",
])
def test_clean_removes_page_leftovers_without_removing_prose(footer):
    intro = "This invented policy explains how to submit a new application for an example account."
    outro = "The reader can also call their own adviser for help."
    cleaned = clean.clean_record({"text": f"{intro}\n 2 | Page\n{footer}\n{outro}"})
    assert cleaned["text"] == f"{intro}\n{outro}"


def test_clean_excludes_undated_zerodha_but_keeps_other_legacy_sources():
    record = {"text": "This invented policy explains how to submit a new application for an example account."}
    assert clean.clean_record({**record, "source_domain": "zerodha"}) is None
    assert clean.clean_record({**record, "source_domain": "zerodha", "fetched_at": "2027-01-01"})
    assert clean.clean_record({**record, "source_domain": "amfi"})
