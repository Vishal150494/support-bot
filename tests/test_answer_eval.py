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
