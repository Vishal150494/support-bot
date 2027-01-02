from scripts.demo import format_answer
from src.generation.answer import answer_question


def test_answer_kinds_group_whole_segments_and_list_sources_once():
    chunks = [
        {"chunk_id": key, "title": title, "source_url": url, "source_domain": "sebi", "text": "Example"}
        for key, title, url in [
            ("a", "First source", "https://example.test/a"),
            ("b", "Second source", "https://example.test/b"),
            ("bad", "Invalid source", "javascript:example"),
        ]
    ]

    class Model:
        def generate_json(self, **kwargs):
            return {"answerable": True, "refusal_reason": "none", "answer_segments": [
                {"text": "Pay Rs. 100 by 1.30 p.m.", "chunk_ids": ["a"]},
                {"text": "Third sentence.", "kind": "text", "chunk_ids": ["a"]},
                {"text": "Fourth sentence.", "chunk_ids": ["b", "bad"]},
                {"text": "Last paragraph.", "chunk_ids": ["b"]},
                {"text": "Open the page.", "kind": "step", "chunk_ids": ["a"]},
                {"text": "Pick an option.", "kind": "step", "chunk_ids": ["b"]},
                {"text": "One option.", "kind": "bullet", "chunk_ids": ["a"]},
            ]}

    answer = answer_question("Example question", llm=Model(), search=lambda query, n_results: chunks)
    assert [segment.kind for segment in answer.segments] == ["text", "text", "text", "text", "step", "step", "bullet"]
    assert format_answer(answer) == (
        "Pay Rs. 100 by 1.30 p.m. Third sentence. Fourth sentence.\n\n"
        "Last paragraph.\n\n"
        "1. Open the page.\n2. Pick an option.\n\n"
        "- One option.\n\n"
        "Sources\nFirst source — https://example.test/a\nSecond source — https://example.test/b"
    )
