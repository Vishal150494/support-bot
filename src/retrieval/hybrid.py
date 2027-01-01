"""Fuse vector retrieval with BM25 matches from the same Chroma collection."""

import re
from collections import defaultdict
from functools import lru_cache
from urllib.parse import unquote, urlsplit

from rank_bm25 import BM25Okapi

from src import config
from src.retrieval import retriever


def _fusion_scores(rankings: list[list[str]], k: int) -> dict[str, float]:
    scores = defaultdict(float)
    for ranking in rankings:
        for rank, chunk_id in enumerate(dict.fromkeys(ranking), start=1):
            scores[chunk_id] += 1 / (k + rank)
    return scores


def reciprocal_rank_fusion(rankings: list[list[str]], k: int = 60) -> list[str]:
    scores = _fusion_scores(rankings, k)
    return sorted(scores, key=scores.__getitem__, reverse=True)


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.casefold())


class KeywordIndex:
    def __init__(self, chunks):
        self.chunks = {chunk["chunk_id"]: chunk for chunk in chunks}
        self.ids = list(self.chunks)
        self.words = [
            _words(" ".join([
                chunk["title"], chunk["text"],
                *(unquote(urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1])
                  for url in (chunk.get("source_url", ""), *chunk.get("alternate_urls", []))),
            ]))
            for chunk in self.chunks.values()
        ]
        self.bm25 = BM25Okapi(self.words) if any(self.words) else None

    def search(self, query, n_results=5) -> list[str]:
        terms = set(_words(query))
        if not terms or self.bm25 is None or n_results <= 0:
            return []
        scores = self.bm25.get_scores(sorted(terms))
        matched = (i for i, words in enumerate(self.words) if terms.intersection(words))
        ranked = sorted(matched, key=scores.__getitem__, reverse=True)
        return [self.ids[i] for i in ranked[:n_results]]


@lru_cache(maxsize=1)
def _keyword_index(db_dir, collection_name, collection_id) -> KeywordIndex:
    # The collection ID changes after a rebuild, invalidating the cached snapshot.
    data = retriever._collection().get(include=["metadatas", "documents"])
    return KeywordIndex(
        retriever._result(chunk_id, text, meta, 0.0)
        for chunk_id, text, meta in zip(data["ids"], data["documents"], data["metadatas"])
    )


def search(query, n_results=5) -> list[dict]:
    if n_results <= 0:
        return []
    collection = retriever._collection()
    index = _keyword_index(config.DB_DIR, config.COLLECTION_NAME, collection.id)
    candidates = max(30, n_results)
    vector = retriever.search_text(query, n_results=candidates)
    rankings = [[hit["chunk_id"] for hit in vector], index.search(query, candidates)]
    scores = _fusion_scores(rankings, 60)
    hits = {hit["chunk_id"]: hit for hit in vector}
    return [
        {**(hits.get(chunk_id) or index.chunks[chunk_id]), "score": scores[chunk_id]}
        for chunk_id in sorted(scores, key=scores.__getitem__, reverse=True)[:n_results]
    ]
