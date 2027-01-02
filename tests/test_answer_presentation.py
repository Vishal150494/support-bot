from scripts.demo import format_answer
from src.generation.answer import answer_question


def test_answer_kinds_group_text_and_number_sources_once():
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
                {"text": "First sentence. Second sentence.", "chunk_ids": ["a"]},
                {"text": "Third sentence.", "kind": "text", "chunk_ids": ["a"]},
                {"text": "Fourth sentence.", "chunk_ids": ["b", "bad"]},
                {"text": "Open the page.", "kind": "step", "chunk_ids": ["a"]},
                {"text": "Pick an option.", "kind": "step", "chunk_ids": ["b"]},
                {"text": "One option.", "kind": "bullet", "chunk_ids": ["a"]},
            ]}

    answer = answer_question("Example question", llm=Model(), search=lambda query, n_results: chunks)
    assert [segment.kind for segment in answer.segments] == ["text", "text", "text", "step", "step", "bullet"]
    assert format_answer(answer) == (
        "First sentence. Second sentence. Third sentence. [1]\n\n"
        "Fourth sentence. [2]\n\n"
        "1. Open the page. [1]\n2. Pick an option. [2]\n\n"
        "- One option. [1]\n\n"
        "Sources\n[1] First source — https://example.test/a\n[2] Second source — https://example.test/b"
    )
