import json
from types import SimpleNamespace

from src.ingestion import chunk, scrape_zerodha, scraping


def test_zerodha_saves_each_article_and_only_resumes_missing_ones(tmp_path, monkeypatch):
    first = "https://support.zerodha.com/category/funds/add/articles/first"
    second = "https://support.zerodha.com/category/funds/add/articles/second"
    denied = "https://support.zerodha.com/category/funds/add/articles/denied"
    output = tmp_path / "articles.jsonl"
    calls = []

    def get(url, **kwargs):
        assert "headers" not in kwargs
        calls.append(url)
        if url.endswith("/robots.txt"):
            text = "User-agent: *\nDisallow: /category/funds/add/articles/denied"
        elif url.endswith("/sitemap.xml"):
            text = '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            text += "".join(f"<url><loc>{item}</loc></url>" for item in [first, second, denied])
            text += "</urlset>"
        else:
            if url == second:
                assert json.loads(output.read_text(encoding="utf-8"))["source_url"] == first
            text = "<h1>Title</h1><div>Article body</div>"
        return SimpleNamespace(text=text, content=text.encode(), status_code=200, raise_for_status=lambda: None)

    monkeypatch.setattr(scrape_zerodha.requests, "get", get)
    monkeypatch.setattr(scraping.time, "sleep", lambda _: None)
    monkeypatch.setattr(scrape_zerodha, "OUTPUT_DIR", tmp_path)
    scrape_zerodha.run(limit=None)
    scrape_zerodha.run(limit=None)
    records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert [record["source_url"] for record in records] == [first, second]
    assert all(record["fetched_at"].endswith("+00:00") for record in records)
    assert calls.count(first) == calls.count(second) == 1
    assert denied not in calls


def test_chunk_carries_fetch_timestamp(tmp_path, monkeypatch):
    source = tmp_path / "cleaned.jsonl"
    output = tmp_path / "chunks.jsonl"
    record = {
        "source_url": "https://example.test",
        "source_domain": "sebi",
        "source_category": "test",
        "title": "Example",
        "text": "A sample fact.",
        "fetched_at": "2026-06-01T00:00:00+00:00",
    }
    source.write_text(json.dumps(record) + "\n", encoding="utf-8")
    monkeypatch.setattr(chunk, "CLEANED_FILE", source)
    monkeypatch.setattr(chunk, "OUTPUT_FILE", output)
    chunk.run()
    assert json.loads(output.read_text(encoding="utf-8"))["fetched_at"] == record["fetched_at"]
