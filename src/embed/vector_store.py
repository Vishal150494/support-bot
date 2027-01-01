"""Builds and queries a ChromaDB vector store from pre-computed embeddings.

Build (ingestion):
  Loads embeddings.npy + chunks.jsonl (must be parallel / same row order),
  upserts everything into a persistent ChromaDB collection with cosine distance.

Query (retrieval):
  search_text(query, n_results) embeds the query with encode_query() and
  returns the top-n chunks with metadata and similarity scores.

Input:  data/processed/embeddings.npy   — float32 [n_chunks, 1024]
        data/processed/chunks.jsonl     — parallel metadata per row
Output: data/vectordb/                  — persistent ChromaDB on disk
"""

import hashlib
import json
from pathlib import Path
from uuid import uuid4

import chromadb
import numpy as np

from src import config

PROCESSED_DIR = Path(__file__).parents[2] / "data" / "processed"
CHUNKS_FILE   = PROCESSED_DIR / "chunks.jsonl"
EMBED_FILE    = PROCESSED_DIR / "embeddings.npy"
UPSERT_BATCH    = 500   # stay well under ChromaDB's internal batch limit


def _collection() -> chromadb.Collection:
    client = chromadb.PersistentClient(path=str(config.DB_DIR))
    return client.get_or_create_collection(
        name=config.COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},  # embeddings are L2-normalised
    )


def build(*, verify: bool = False) -> None:
    """Load embeddings + chunks and upsert into the ChromaDB collection."""
    if not EMBED_FILE.exists():
        raise FileNotFoundError(f"Run embed.py (or Colab notebook) first: {EMBED_FILE}")
    if not CHUNKS_FILE.exists():
        raise FileNotFoundError(f"Run chunk.py first: {CHUNKS_FILE}")

    embeddings = np.load(EMBED_FILE, allow_pickle=False)
    chunk_bytes = CHUNKS_FILE.read_bytes()
    records = [json.loads(line) for line in chunk_bytes.decode("utf-8").splitlines()]

    if len(embeddings) != len(records):
        raise ValueError(
            f"Row mismatch: {len(embeddings)} embeddings vs {len(records)} chunks. "
            "Re-run chunk.py then embed.py to realign."
        )

    if not verify:
        _upsert(_collection(), records, embeddings)
        return

    expected = {
        "chunks_sha256": hashlib.sha256(chunk_bytes).hexdigest(),
        "model_id": config.MODEL_ID,
        "row_count": len(records),
        "input_format": config.EMBEDDING_INPUT_FORMAT,
    }
    metadata = json.loads(EMBED_FILE.with_suffix(".meta.json").read_text(encoding="utf-8"))
    if metadata != expected:
        raise ValueError("Embedding metadata and chunks do not match")
    if not records or embeddings.shape != (len(records), 1024) or embeddings.dtype != np.float32:
        raise ValueError("Expected non-empty float32 embeddings with 1024 columns")
    if not np.isfinite(embeddings).all() or len({r["chunk_id"] for r in records}) != len(records):
        raise ValueError("Embeddings must be finite and chunk IDs must be unique")

    client = chromadb.PersistentClient(path=str(config.DB_DIR))
    name = config.COLLECTION_NAME
    temporary = client.create_collection(f"build-{uuid4().hex}", metadata={"hnsw:space": "cosine"})
    old = None
    try:
        _upsert(temporary, records, embeddings)
        if any(collection.name == name for collection in client.list_collections()):
            old = client.get_collection(name)
            old.modify(name=f"previous-{uuid4().hex}")
        try:
            temporary.modify(name=name)
        except Exception:
            if old is not None:
                old.modify(name=name)
            raise
    except Exception:
        client.delete_collection(temporary.name)
        raise
    if old is not None:
        client.delete_collection(old.name)


def _upsert(col: chromadb.Collection, records: list[dict], embeddings: np.ndarray) -> None:
    print(f"Indexing {len(records)} chunks into '{config.COLLECTION_NAME}' …")

    for start in range(0, len(records), UPSERT_BATCH):
        batch_recs  = records[start : start + UPSERT_BATCH]
        batch_embs  = embeddings[start : start + UPSERT_BATCH]

        col.upsert(
            ids        = [r["chunk_id"] for r in batch_recs],
            embeddings = batch_embs.tolist(),
            documents  = [r["text"] for r in batch_recs],
            metadatas  = [
                {
                    "source_domain":   r["source_domain"],
                    "source_category": r["source_category"],
                    "source_url":      r["source_url"],
                    "title":           r["title"],
                    **({"fetched_at": r["fetched_at"]} if r.get("fetched_at") else {}),
                    **({"alternate_urls": r["alternate_urls"]} if r.get("alternate_urls") else {}),
                }
                for r in batch_recs
            ],
        )
        print(f"  upserted {start + len(batch_recs)}/{len(records)}")

    print(f"Done. Collection '{config.COLLECTION_NAME}' has {col.count()} items -> {config.DB_DIR}")


def run() -> None:
    build()


if __name__ == "__main__":
    run()
