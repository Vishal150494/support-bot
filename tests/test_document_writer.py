import pytest

from src.documents.writer import write_document


@pytest.mark.parametrize("question", ["Brokerage charges", "GTT order"])
def test_short_question_only_matches_entire_title_or_heading(question):
    paragraph = f"{question} are available on the platform."
    fact = f"{question} on futures"
    request = "Send this as a PDF"
    source = {
        "chunk_id": "c1", "title": "Platform guide", "text": paragraph,
        "source_url": "https://example.test/guide", "source_domain": "zerodha",
    }

    class Model:
        def generate_json(self, **kwargs):
            return {
                "answerable": True, "refusal_reason": "none", "title": f"  {question.upper()}?!",
                "sections": [
                    {"heading": f"{question.lower()} :",
                     "paragraphs": [{"text": paragraph, "label": question, "chunk_ids": ["c1"]}],
                     "table": {"columns": [question], "rows": [{"cells": [fact], "chunk_ids": ["c1"]}]}},
                    {"heading": f"{question} on the platform", "paragraphs": [
                        {"text": request, "chunk_ids": ["c1"]},
                    ], "table": None},
                ],
            }

    result = write_document(request, format="pdf", question=question, answer=None, llm=Model(),
                            search=lambda query, n_results: [source])
    assert result.title == f"{question} on the platform"
    overview, details = result.sections
    assert overview.heading == "Overview"
    assert overview.paragraphs[0].text == paragraph
    assert overview.paragraphs[0].label == question
    assert overview.table.columns == [question]
    assert overview.table.rows[0].cells == [fact]
    assert details.paragraphs[0].text == request
