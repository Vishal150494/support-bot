"""Report retrieval hit rates and missed questions."""

import argparse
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


def chunk_source_keys(chunk: dict) -> set[str]:
    return {source_key(url) for url in (chunk["source_url"], *chunk.get("alternate_urls", []))}


def missing_source_keys(questions, chunks) -> set[str]:
    expected = {key for question in questions for key in question["sources"]}
    for chunk in chunks:
        expected.difference_update(chunk_source_keys(chunk))
    return expected


def _ranks(questions, search, k: int) -> list[tuple[dict, int | None]]:
    ranks = []
    for question in questions:
        if question["expected"] != "answer":
            continue
        sources = set(question["sources"])
        hits = search(question["question"], n_results=k)[:k] if k > 0 else []
        rank = next(
            (i for i, hit in enumerate(hits, 1) if sources & chunk_source_keys(hit)),
            None,
        )
        ranks.append((question, rank))
    return ranks


def hit_rate(questions, search, k: int = 5) -> float:
    ranks = _ranks(questions, search, k)
    return sum(rank is not None for _, rank in ranks) / len(ranks) if ranks else 0.0


def _report(ranks: list[tuple[dict, int | None]]) -> list[int]:
    counts = []
    for k in (1, 3, 5):
        hits = sum(rank is not None and rank <= k for _, rank in ranks)
        counts.append(hits)
        rate = hits / len(ranks) if ranks else 0.0
        print(f"Hit rate at {k}: {hits}/{len(ranks)} ({rate:.1%})")
    for question, rank in ranks:
        if rank is None:
            print(f"Missed {question['id']}: {question['question']}")
    return counts


def main() -> None:
    from src.retrieval.default import search as default_search
    from src.retrieval.retriever import search_text

    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--compare", action="store_true", help="also evaluate hybrid retrieval")
    mode.add_argument("--check-sources", action="store_true", help="check saved chunks without loading the index")
    args = parser.parse_args()
    questions = json.loads(Path(__file__).with_name("questions.json").read_text(encoding="utf-8"))
    if args.check_sources:
        from src.ingestion.chunk import OUTPUT_FILE

        with OUTPUT_FILE.open(encoding="utf-8") as chunks:
            missing = missing_source_keys(questions, map(json.loads, chunks))
        total = len({key for question in questions for key in question["sources"]})
        print(f"Covered source keys: {total - len(missing)}/{total}")
        for key in sorted(missing):
            print(f"Missing source: {key}")
        return
    if not args.compare:
        print("Default retrieval")
        _report(_ranks(questions, default_search, 5))
        return

    from src.retrieval.hybrid import search

    print("Vector retrieval")
    vector = _report(_ranks(questions, search_text, 5))
    print("Hybrid retrieval")
    hybrid = _report(_ranks(questions, search, 5))
    better = (hybrid[2], hybrid[0]) > (vector[2], vector[0])
    print(f"Preferred retrieval: {'hybrid' if better else 'vector'}")


if __name__ == "__main__":
    main()
