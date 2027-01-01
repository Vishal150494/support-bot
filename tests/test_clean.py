import json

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
