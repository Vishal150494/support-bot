import json
import sys

from eval import run_answers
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


def test_backup_cli_uses_only_cloudflare_and_its_checkpoint(tmp_path, monkeypatch, capsys):
    from src.ingestion import chunk

    (tmp_path / "questions.json").write_text(json.dumps([{
        "id": "q1", "question": "What is a SIP?", "expected": "answer", "sources": ["guide"],
    }]), encoding="utf-8")
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(json.dumps({
        "chunk_id": "c1", "title": "Guide", "text": "A SIP invests regularly.",
        "source_url": "https://example.test/guide", "source_domain": "example.test",
    }) + "\n", encoding="utf-8")
    calls = []

    class FakeCloudflare:
        def generate_json(self, **kwargs):
            calls.append(kwargs)
            return {"answerable": True, "refusal_reason": "none", "answer_segments": [
                {"text": "A SIP invests regularly.", "chunk_ids": ["c1"]},
            ]}

    def no_gemini(**kwargs):
        raise AssertionError("Gemini used")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_answers, "__file__", str(tmp_path / "run_answers.py"))
    monkeypatch.setattr(run_answers, "CloudflareLLM", FakeCloudflare)
    monkeypatch.setattr(run_answers, "GeminiLLM", no_gemini)
    monkeypatch.setattr(run_answers, "search", lambda query, n_results: [
        json.loads(chunks.read_text(encoding="utf-8").strip()),
    ])
    monkeypatch.setattr(chunk, "OUTPUT_FILE", chunks)
    monkeypatch.setattr(sys, "argv", ["run_answers", "--backup", "--output", "ignored.json"])

    run_answers.main()

    output = tmp_path / "data/eval/answers-backup.json"
    assert len(calls) == 1 and output.exists() and not (tmp_path / "ignored.json").exists()
    assert json.loads(output.read_text(encoding="utf-8"))["q1"]["status"] == "answered"
    assert "Answers citing an expected source: 1/1" in capsys.readouterr().out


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
