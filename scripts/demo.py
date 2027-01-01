"""Run the support bot in the terminal."""

import sys

from src.generation.answer import answer_question
from src.generation.llm import GeminiLLM, LLMError
from src.retrieval.retriever import search_text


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
            answer = answer_question(question, llm=llm, search=search_text)
        except LLMError as error:
            print(str(error))
            continue
        except Exception:
            print("The support search could not complete. Try again.")
            continue
        if answer.message:
            print(answer.message)
        for segment in answer.segments:
            print(segment.text)
            for citation in segment.citations:
                print(f"  {citation.title}: {citation.url}")


if __name__ == "__main__":
    main()
