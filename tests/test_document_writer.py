import pytest

from src.documents.writer import write_document
from src.generation.answer import Answer, Segment
from src.generation.llm import SMALL_MODEL, STRONG_MODEL, InvalidReply, LLMError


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


def test_a_label_with_no_additional_facts_is_shown_plainly():
    reply = _table_reply(["0.15", "0.10"])
    result, _ = _write_rates("pdf", [reply])
    paragraph = result.sections[0].paragraphs[0]
    assert (paragraph.text, paragraph.kind, paragraph.label) == ("Weekly", "text", "")


def test_invalid_strong_model_reply_falls_back_to_flash_lite():
    calls = []

    class Model:
        def generate_json(self, **kwargs):
            calls.append(kwargs["model"])
            if kwargs["model"] == STRONG_MODEL:
                raise InvalidReply("invalid document")
            return {
                "answerable": True, "refusal_reason": "none", "title": "SIP guide",
                "sections": [{"heading": "SIP basics", "paragraphs": [
                    {"text": "A SIP invests regularly.", "chunk_ids": ["c1"]},
                ], "table": None}],
            }

    answer = Answer("answered", None, "", [Segment("A SIP invests regularly.", [])])
    result = write_document(
        "Put this in a PDF", format="pdf", question="What is a SIP?", answer=answer, llm=Model(),
        search=lambda query, n_results: [{
            "chunk_id": "c1", "title": "SIP guide", "text": "A SIP invests regularly.",
            "source_url": "https://example.test/sip", "source_domain": "zerodha",
        }],
    )
    assert result.status == "written"
    assert calls == [STRONG_MODEL, SMALL_MODEL]


def test_repeated_label_is_removed_only_when_separator_has_following_space():
    class Model:
        def generate_json(self, **kwargs):
            return {
                "answerable": True, "refusal_reason": "none", "title": "Futures guide",
                "sections": [{"heading": "Futures", "paragraphs": [
                    {"text": "Stop-loss orders limit a loss.", "label": "Stop", "chunk_ids": ["c1"]},
                    {"text": "Futures: 0.05%", "label": "Futures", "chunk_ids": ["c1"]},
                    {"text": "Futures – 0.05%", "label": "Futures", "chunk_ids": ["c1"]},
                ], "table": None}],
            }

    result = write_document("Make a PDF", format="pdf", question=None, answer=None, llm=Model(), search=lambda q, **kwargs: [{
        "chunk_id": "c1", "title": "Futures", "text": "Future contracts are traded.",
        "source_url": "https://example.test/futures", "source_domain": "zerodha",
    }])
    assert [paragraph.text for paragraph in result.sections[0].paragraphs] == [
        "Stop-loss orders limit a loss.", "0.05%", "0.05%",
    ]


@pytest.mark.parametrize("corrected", [True, False])
def test_csv_checks_the_exported_cells_for_both_percentage_bases(corrected):
    first = _table_reply(["0.15 (intrinsic value)", "0.10"])
    second = _table_reply(["0.15 (intrinsic value)", "0.10 (premium)"]) if corrected else first
    calls = []
    if corrected:
        result, _ = _write_rates("csv", [first, second], calls)
        assert result.sections[0].table.rows[1].cells[0] == "0.10 (premium)"
    else:
        with pytest.raises(LLMError):
            _write_rates("csv", [first, second], calls)
    assert [call["model"] for call in calls] == [STRONG_MODEL, SMALL_MODEL]
    assert calls[1]["prompt"].split("</document_request>")[-1].find("premium") >= 0


@pytest.mark.parametrize("format", ["csv", "xlsx"])
@pytest.mark.parametrize(("basis", "cell"), [
    ("the premium received", "Premium"),
    ("the premium on the sell side", "Premium"),
    ("the intrinsic value of an exercised option", "Intrinsic value"),
    ("the premium at the time of sale", "Premium"),
    ("your total premium", "Premium"),
])
def test_spreadsheet_keeps_the_first_basis_word_for_rates_it_exports(format, basis, cell):
    reply = _table_reply(["0.150", cell])
    result, calls = _write_rates(
        format, [reply, reply], previous_text=f"The rate is .15% of {basis}. An example mentions 90% of traders.",
    )
    assert result.status == "written"
    assert [call["model"] for call in calls] == [STRONG_MODEL]


def _table_reply(values):
    return {
        "answerable": True, "refusal_reason": "none", "title": "Billing options",
        "sections": [{
            "heading": "Frequency options",
            "paragraphs": [
                {"text": "Weekly frequency option.", "label": "Weekly", "kind": "bullet", "chunk_ids": ["c1"]},
                {"text": "This note mentions the premium.", "chunk_ids": ["c1"]},
            ],
            "table": {"columns": ["Rate (%)"], "rows": [{"cells": [value], "chunk_ids": ["c1"]} for value in values]},
        }],
    }


@pytest.mark.parametrize(("request_text", "include_sources"), [
    ("Create a CSV including the sources", True),
    ("Make a CSV that includes the source links", True),
    ("Create a CSV not including the sources", False),
    ("Create a CSV with references, but not including the source links", False),
    ("Create a CSV without including the sources", False),
    ("Create a CSV including the links, but no sources", False),
])
def test_csv_interprets_including_and_explicit_source_exclusions(request_text, include_sources):
    document, _ = _write_rates("csv", [_table_reply(["25"])], request=request_text)
    assert document.include_sources is include_sources


def _write_rates(
    format, replies, calls=None, *, request="Put that in a file",
    previous_text="Use 0.15% of intrinsic value and 0.10% of the premium.",
):
    calls = [] if calls is None else calls
    previous = Answer("answered", None, "", [Segment(previous_text, [])])

    class Model:
        def generate_json(self, **kwargs):
            calls.append(kwargs)
            return replies[len(calls) - 1]

    return write_document(
        request, format=format, question="What are the rates?", answer=previous, llm=Model(),
        search=lambda query, n_results: [{
            "chunk_id": "c1", "title": "Rates", "text": previous.segments[0].text,
            "source_url": "https://example.test/rates", "source_domain": "zerodha",
        }],
    ), calls
