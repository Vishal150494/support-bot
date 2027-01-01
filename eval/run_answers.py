"""Run the answer and refusal eval with an on-disk checkpoint."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from eval.run_retrieval import source_key
from src.generation.answer import answer_question
from src.generation.llm import GeminiLLM, LLMError, QuotaExceeded
from src.retrieval.retriever import search_text


def run(questions: list[dict], output: Path, *, llm, search) -> dict:
    results = json.loads(output.read_text(encoding="utf-8")) if output.exists() else {}
    output.parent.mkdir(parents=True, exist_ok=True)
    pending = output.with_suffix(".tmp")
    for question in questions:
        identifier = question["id"]
        if identifier in results and results[identifier]["status"] != "error":
            continue
        try:
            result = asdict(answer_question(question["question"], llm=llm, search=search))
        except QuotaExceeded:
            print("Gemini quota reached. The evaluation can resume from its checkpoint.")
            break
        except LLMError:
            result = {"status": "error"}
        results[identifier] = result
        pending.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        pending.replace(output)
    return results


def report(questions: list[dict], results: dict) -> None:
    answers = refusals = correct_answers = correct_refusals = 0
    for question in questions:
        expected = question["expected"]
        result = results.get(question["id"], {})
        status = result.get("status", "pending")
        reason = result.get("refusal_reason")
        if expected == "answer":
            answers += 1
            cited = {
                source_key(citation["url"])
                for segment in result.get("segments", [])
                for citation in segment["citations"]
            }
            correct = status == "answered" and bool(cited.intersection(question["sources"]))
            correct_answers += correct
        else:
            refusals += 1
            correct = status == "refused" and reason == expected
            correct_refusals += correct
        if not correct:
            actual = reason or status
            if expected == "answer" and status == "answered":
                actual = "answered without an expected source"
            print(f"{question['id']}: expected {expected}, got {actual}")
    print(f"Answers citing an expected source: {correct_answers}/{answers}")
    print(f"Refusals with the expected reason: {correct_refusals}/{refusals}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/eval/answers.json"))
    args = parser.parse_args()
    questions = json.loads(Path(__file__).with_name("questions.json").read_text(encoding="utf-8"))
    report(questions, run(questions, args.output, llm=GeminiLLM(attempts=1), search=search_text))


if __name__ == "__main__":
    main()
