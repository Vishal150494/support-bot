from eval.run_answers import report, run
from src.generation.answer import Answer
from src.generation.llm import QuotaExceeded


def test_answer_eval_resumes_at_quota_boundary(tmp_path, monkeypatch, capsys):
    calls = []

    def ask(question, **kwargs):
        calls.append(question)
        if len(calls) == 2:
            raise QuotaExceeded()
        return Answer("refused", "out_of_scope", "Example refusal")

    monkeypatch.setattr("eval.run_answers.answer_question", ask)
    questions = [
        {"id": name, "question": name, "expected": "out_of_scope", "sources": []}
        for name in ("first", "second")
    ]
    path = tmp_path / "results.json"
    assert set(run(questions, path, llm=None, search=None)) == {"first"}
    result = run(questions, path, llm=None, search=None)
    assert calls == ["first", "second", "second"]
    report(questions, result)
    assert "Refusals with the expected reason: 2/2" in capsys.readouterr().out
import json
import sys

from eval import run_answers


def test_report_only_scores_matching_alias_for_the_cited_chunk(tmp_path, monkeypatch, capsys):
    questions = [
        {"id": key, "expected": "answer", "sources": ["expected-article"]}
        for key in ("alias", "different-chunk")
    ]
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(json.dumps({
        "chunk_id": "match", "source_url": "https://example.test/main",
        "alternate_urls": ["https://example.test/expected-article"],
    }), encoding="utf-8")
    (tmp_path / "questions.json").write_text(json.dumps(questions), encoding="utf-8")
    output = tmp_path / "saved.json"
    output.write_text(json.dumps({
        key: {"status": "answered", "segments": [{"citations": [
            {"chunk_id": chunk, "url": "https://example.test/main"},
        ]}]} for key, chunk in (("alias", "match"), ("different-chunk", "other"))
    }), encoding="utf-8")
    original = output.read_bytes()

    def unexpected_gemini(*args, **kwargs):
        raise AssertionError("Report-only mode must not construct Gemini")

    monkeypatch.setattr(run_answers, "__file__", str(tmp_path / "run_answers.py"))
    monkeypatch.setattr(run_answers, "GeminiLLM", unexpected_gemini)
    monkeypatch.setattr("src.ingestion.chunk.OUTPUT_FILE", chunks)
    monkeypatch.setattr(sys, "argv", ["run_answers", "--report-only", "--output", str(output)])
    run_answers.main()
    report_text = capsys.readouterr().out
    assert "Answers citing an expected source: 1/2" in report_text
    assert "different-chunk: expected answer" in report_text
    assert output.read_bytes() == original
