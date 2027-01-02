"""Run the support bot in the terminal."""

import sys
from itertools import groupby
from urllib.parse import urlsplit

from src.generation.answer import Answer, answer_question
from src.generation.llm import GeminiLLM, LLMError
from src.retrieval.default import search


def format_answer(answer: Answer) -> str:
    sources = {}
    parts = [answer.message] if answer.message else []
    for segment in answer.segments:
        for citation in segment.citations:
            try:
                address = urlsplit(citation.url)
            except ValueError:
                continue
            if address.scheme not in ("http", "https") or not address.netloc:
                continue
            sources.setdefault(citation.url, citation.title)

    for kind, group in groupby(answer.segments, key=lambda segment: segment.kind):
        texts = [segment.text for segment in group]
        if kind != "text":
            lines = []
            for index, text in enumerate(texts, 1):
                marker = f"{index}." if kind == "step" else "-"
                lines.append(f"{marker} {text}")
            parts.append("\n".join(lines))
        else:
            parts.extend(" ".join(texts[start:start + 3]) for start in range(0, len(texts), 3))
    if sources:
        parts.append("Sources\n" + "\n".join(f"{title} — {url}" for url, title in sources.items()))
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
