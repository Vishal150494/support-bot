from eval import run_retrieval


def test_coverage_checks_alternate_keys_and_reports_only_missing_sources():
    questions = [{"sources": ["main-faq", "other", "missing"]}]
    chunks = [{"source_url": "https://example.test/main-faq", "alternate_urls": ["https://example.test/other.pdf"]}]
    assert run_retrieval.missing_source_keys(questions, chunks) == {"missing"}


def test_hit_rate_matches_an_alias_only_at_its_rank():
    questions = [{"expected": "answer", "question": "Which form?", "sources": ["Alternate"]}]
    hits = [
        {"source_url": "https://example.test/unrelated"},
        {"source_url": "https://example.test/main", "alternate_urls": ["https://example.test/?zoneName=Alternate"]},
    ]

    def search(query, n_results):
        return hits[:n_results]

    assert run_retrieval.hit_rate(questions, search, k=1) == 0
    assert run_retrieval.hit_rate(questions, search, k=2) == 1
