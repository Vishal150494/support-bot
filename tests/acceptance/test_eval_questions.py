import pytest


def test_question_file_is_consistent(questions):
    assert len({q["id"] for q in questions}) == len(questions) == 40
    allowed = {"answer", "investment_advice", "requires_current_data", "out_of_scope"}
    for q in questions:
        assert q["expected"] in allowed
        assert bool(q["sources"]) == (q["expected"] == "answer")


@pytest.mark.stage(3)
def test_hit_rate_counts_a_question_once_and_only_in_the_top_results():
    from eval.run_retrieval import hit_rate

    questions = [
        {"id": "a", "question": "a", "expected": "answer", "sources": ["blue-orders", "other"]},
        {"id": "b", "question": "b", "expected": "answer", "sources": ["DirectPlan"]},
        {"id": "c", "question": "c", "expected": "answer", "sources": ["1730356475310"]},
        {"id": "d", "question": "d", "expected": "answer", "sources": ["blue"]},
        {"id": "e", "question": "e", "expected": "out_of_scope", "sources": []},
    ]
    urls = {
        "a": ["https://x.test/articles/blue-orders", "https://x.test/articles/other"],
        "b": ["https://y.test/info?zoneName=DirectPlan"],
        "c": ["https://z.test/none", "https://z.test/none2", "https://z.test/1730356475310.pdf"],
        "d": ["https://x.test/articles/blue-orders"],
    }

    def search(query, n_results=5):
        return [{"source_url": u} for u in urls[query]][:n_results]

    assert hit_rate(questions, search, k=5) == pytest.approx(3 / 4)
    assert hit_rate(questions, search, k=2) == pytest.approx(2 / 4)
