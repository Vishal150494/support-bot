"""Run the answer and refusal eval with an on-disk checkpoint."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from eval.run_retrieval import chunk_source_keys, source_key
from src.generation.answer import answer_question
from src.generation.cloudflare import CloudflareLLM
from src.generation.llm import GeminiLLM, LLMError, QuotaExceeded
from src.retrieval.default import search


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
            print("Model quota reached. The evaluation can resume from its checkpoint.")
            break
        except LLMError:
            result = {"status": "error"}
        results[identifier] = result
        pending.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        pending.replace(output)
    return results


def report(questions: list[dict], results: dict, *, chunks=()) -> None:
    sources = {chunk["chunk_id"]: chunk_source_keys(chunk) for chunk in chunks}
    answers = refusals = correct_answers = correct_refusals = 0
    for question in questions:
        expected = question["expected"]
        result = results.get(question["id"], {})
        status = result.get("status", "pending")
        reason = result.get("refusal_reason")
        if expected == "answer":
            answers += 1
            cited = set()
            for segment in result.get("segments", []):
                for citation in segment["citations"]:
                    cited.add(source_key(citation["url"]))
                    cited.update(sources.get(citation.get("chunk_id"), ()))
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
    from src.ingestion.chunk import OUTPUT_FILE

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/eval/answers.json"))
    parser.add_argument("--report-only", action="store_true", help="score the saved results without model calls")
    parser.add_argument("--backup", action="store_true", help="run only Cloudflare and save to answers-backup.json")
    args = parser.parse_args()
    if args.backup:
        args.output = Path("data/eval/answers-backup.json")
    questions = json.loads(Path(__file__).with_name("questions.json").read_text(encoding="utf-8"))
    if args.report_only:
        results = json.loads(args.output.read_text(encoding="utf-8"))
    else:
        llm = CloudflareLLM() if args.backup else GeminiLLM(attempts=1)
        results = run(questions, args.output, llm=llm, search=search)
    with OUTPUT_FILE.open(encoding="utf-8") as chunks:
        report(questions, results, chunks=map(json.loads, chunks))


if __name__ == "__main__":
    main()
