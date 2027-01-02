"""Run the support bot in the terminal."""

import re
import sys
from itertools import groupby
from urllib.parse import urlsplit

from src.generation.answer import Answer, answer_question
from src.generation.llm import GeminiLLM, LLMError
from src.retrieval.default import search


def format_answer(answer: Answer) -> str:
    sources = {}
    parts = [answer.message] if answer.message else []

    def references(segment):
        numbers = set()
        for citation in segment.citations:
            try:
                address = urlsplit(citation.url)
            except ValueError:
                continue
            if address.scheme not in ("http", "https") or not address.netloc:
                continue
            number, _ = sources.setdefault(citation.url, (len(sources) + 1, citation.title))
            numbers.add(number)
        return tuple(sorted(numbers))

    def cite(numbers):
        return "".join(f" [{number}]" for number in numbers)

    for kind, group in groupby(answer.segments, key=lambda segment: segment.kind):
        if kind != "text":
            lines = []
            for index, segment in enumerate(group, 1):
                marker = f"{index}." if kind == "step" else "-"
                lines.append(f"{marker} {segment.text}{cite(references(segment))}")
            parts.append("\n".join(lines))
            continue
        sentences = []
        for segment in group:
            numbers = references(segment)
            sentences.extend((sentence, numbers) for sentence in re.split(r"(?<=[.!?])\s+", segment.text))
        for start in range(0, len(sentences), 3):
            pieces = []
            for numbers, run in groupby(sentences[start:start + 3], key=lambda item: item[1]):
                pieces.append(" ".join(sentence for sentence, _ in run) + cite(numbers))
            parts.append(" ".join(pieces))
    if sources:
        parts.append("Sources\n" + "\n".join(f"[{n}] {title} — {url}" for url, (n, title) in sources.items()))
    return "\n\n".join(parts)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    llm = None
    print("Ask a support question. Enter /quit to exit.")
    while True:
        try:
            question = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if question == "/quit":
            return
        if not question:
            continue
        try:
            if llm is None:
                llm = GeminiLLM()
            answer = answer_question(question, llm=llm, search=search)
        except LLMError as error:
            print(str(error))
            continue
        except Exception:
            print("The support search could not complete. Try again.")
            continue
        print(format_answer(answer))


if __name__ == "__main__":
    main()
