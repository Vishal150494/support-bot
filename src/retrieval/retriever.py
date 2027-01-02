"""Queries the ChromaDB vector store built by src/embed/vector_store.py.

search_text(query, n_results) embeds the query with encode_query() and
returns the top-n chunks with metadata and cosine similarity scores.
"""

from __future__ import annotations

from threading import Lock
from typing import TYPE_CHECKING

import chromadb

from src import config

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

# Module-level cache — avoids reloading the model on every search call
_model: SentenceTransformer | None = None
_model_lock = Lock()


def _get_model() -> SentenceTransformer:
    global _model
    with _model_lock:
        if _model is None:
            from huggingface_hub.errors import LocalEntryNotFoundError
            from sentence_transformers import SentenceTransformer

            try:
                _model = SentenceTransformer(config.MODEL_ID, local_files_only=True)
            except (LocalEntryNotFoundError, OSError) as error:
                if not isinstance(error, LocalEntryNotFoundError) and not isinstance(error.__cause__, LocalEntryNotFoundError):
                    raise
                _model = SentenceTransformer(config.MODEL_ID, local_files_only=False)
        return _model


def _collection() -> chromadb.Collection:
    client = chromadb.PersistentClient(path=str(config.DB_DIR))
    return client.get_or_create_collection(
        name=config.COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},  # embeddings are L2-normalised
    )


def _result(chunk_id: str, text: str, meta: dict, score: float) -> dict:
    return {
        "text": text,
        "chunk_id": chunk_id,
        "source_domain": meta["source_domain"],
        "source_category": meta["source_category"],
        "source_url": meta["source_url"],
        "title": meta["title"],
        "score": score,
        **({"alternate_urls": meta["alternate_urls"]} if meta.get("alternate_urls") else {}),
    }


def search_text(
    query: str,
    n_results: int = 5,
    where: dict | None = None,
) -> list[dict]:
    """Embed query with encode_query() and return top-n chunks.

    Each result dict: {text, chunk_id, source_domain, source_category,
                       source_url, title, score, alternate_urls (when present)}
    score is cosine similarity (1.0 = identical, 0.0 = orthogonal).

    'where' is an optional ChromaDB metadata filter, e.g.:
        {"source_domain": "zerodha"}
    """
    query_emb = _get_model().encode_query(
        [query],
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    col = _collection()
    kwargs = dict(
        query_embeddings=query_emb.tolist(),
        n_results=n_results,
        include=["documents", "metadatas", "distances"],
    )
    if where:
        kwargs["where"] = where

    res = col.query(**kwargs)

    return [
        _result(chunk_id, doc, meta, round(1 - dist, 4))
        for chunk_id, doc, meta, dist in zip(
            res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
        )
    ]


def run() -> None:
    results = search_text("what is NAV in mutual funds", n_results=3)
    for r in results:
        print(f"[{r['score']}] {r['title']} ({r['source_domain']})")
        print(f"  {r['text']} …\n")


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    run()
