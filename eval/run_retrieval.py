"""Report retrieval hit rates and missed questions."""

import json
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit


def source_key(url: str) -> str:
    parsed = urlsplit(url)
    zone = parse_qs(parsed.query).get("zoneName")
    if zone:
        return zone[0]
    segment = unquote(parsed.path.rstrip("/").rsplit("/", 1)[-1])
    return segment[:-4] if segment.lower().endswith(".pdf") else segment


def _ranks(questions, search, k: int) -> list[tuple[dict, int | None]]:
    ranks = []
    for question in questions:
        if question["expected"] != "answer":
            continue
        sources = set(question["sources"])
        hits = search(question["question"], n_results=k)[:k] if k > 0 else []
        rank = next(
            (i for i, hit in enumerate(hits, 1) if source_key(hit["source_url"]) in sources),
            None,
        )
        ranks.append((question, rank))
    return ranks


def hit_rate(questions, search, k: int = 5) -> float:
    ranks = _ranks(questions, search, k)
    return sum(rank is not None for _, rank in ranks) / len(ranks) if ranks else 0.0


def main() -> None:
    from src.retrieval.retriever import search_text

    questions = json.loads(Path(__file__).with_name("questions.json").read_text(encoding="utf-8"))
    ranks = _ranks(questions, search_text, 5)
    for k in (1, 3, 5):
        hits = sum(rank is not None and rank <= k for _, rank in ranks)
        rate = hits / len(ranks) if ranks else 0.0
        print(f"Hit rate at {k}: {hits}/{len(ranks)} ({rate:.1%})")
    for question, rank in ranks:
        if rank is None:
            print(f"Missed {question['id']}: {question['question']}")


if __name__ == "__main__":
    main()
