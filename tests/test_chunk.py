import json

import pytest

from src.ingestion import chunk


@pytest.mark.parametrize("cue", ["see", "see,", "and", "or", "refer to", "visit", "read", "check", "note,"])
def test_question_link_stays_in_the_paragraph(cue):
    intro = "A sample explanation with enough detail to remain a full paragraph even without the inline reference."
    text = f"{intro} {cue}\nWhere is the sample form?\nUse the ordinary form for this request."
    pieces = chunk.split_into_chunks(text)
    assert pieces == [f"{intro} {cue} Where is the sample form?\nUse the ordinary form for this request."]


def test_keeps_code_line_after_comma_in_its_paragraph():
    text = "status: failed,\nerror_type: ExampleException?\nThis error indicates a missing field."
    assert chunk.split_into_chunks(text) == [text]


def test_unanswered_headings_attach_backwards_or_are_dropped():
    body = "An invented paragraph with supporting details and enough ordinary text to stand on its own in the corpus."
    assert chunk.split_into_chunks("Where to start?") == []
    assert chunk.split_into_chunks(f"Where to start?\nWhich form?\n{body}\nAny other details?") == [
        f"Which form?\n{body}\nAny other details?"
    ]
    assert chunk.split_into_chunks(f"{body}\nAny other details?\nWhich form?\n{body}")[0].endswith("Any other details?")


def test_unanswered_heading_keeps_context_when_previous_chunk_is_full():
    body = "a " * (chunk.CHUNK_TOKENS * 2)
    question = "Any other details?"
    pieces = chunk.split_into_chunks(f"{body}\n{question}")
    assert pieces[-1].endswith(f"\n{question}")
    assert len(pieces) == 1 or pieces[-1].splitlines()[0].strip()
    assert all(chunk._tokens(piece) <= chunk.CHUNK_TOKENS + chunk.OVERLAP_TOKENS for piece in pieces)


def test_attached_heading_respects_the_answer_chunk_budget():
    heading = "Which form?"
    body = "answer " * ((chunk.CHUNK_TOKENS * 4 - len(heading) - 1) // len("answer "))
    pieces = chunk.split_into_chunks(f"{heading}\n{body.strip()}\nAny other details?")
    assert pieces[-1].endswith("\nAny other details?")
    assert all(len(piece) <= chunk.CHUNK_TOKENS * 4 for piece in pieces)


def test_short_answer_merges_with_neighbour_when_it_fits():
    intro = "Here is a longer introductory paragraph. " * 3
    text = f"{intro.strip()}\n\nWhich form?\nUse the blue form."
    assert len(chunk.split_into_chunks(text)) == 1


def test_chunk_copies_keep_first_record_and_distinct_alternate_urls(tmp_path, monkeypatch):
    source = tmp_path / "cleaned.jsonl"
    output = tmp_path / "chunks.jsonl"
    first = {"source_url": "https://example.test/one", "text": "Same retained text.", "title": "First"}
    other = {**first, "source_url": "https://example.test/two", "title": "Second"}
    distinct = {**other, "text": "Same retained text, plus a detail."}
    source.write_text("".join(
        json.dumps({**row, "source_domain": "sebi", "source_category": "test"}) + "\n"
        for row in [first, other, other, distinct]
    ), encoding="utf-8")
    monkeypatch.setattr(chunk, "CLEANED_FILE", source)
    monkeypatch.setattr(chunk, "OUTPUT_FILE", output)
    chunk.run()
    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert [(row["source_url"], row["text"]) for row in rows] == [
        (first["source_url"], first["text"]), (distinct["source_url"], distinct["text"]),
    ]
    assert rows[0]["title"] == "First"
    assert rows[0]["alternate_urls"] == [other["source_url"]]
