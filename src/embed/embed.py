"""Embeds chunked documents using Qwen3-Embedding-0.6B and saves to disk.

Qwen3-Embedding is asymmetric — use the right method for each side:
  encode_document()  ingestion (this file) — no instruction prefix
  encode_query()     query time (retrieval) — adds task instruction prefix

Refer notebooks/embed_colab.ipynb to run this same script on google colab with T4 GPU.

Input:  data/processed/chunks.jsonl  (produced by chunk.py)
Output: data/processed/embeddings.npy  — float32 [n_chunks, dim], L2-normalised
        chunks.jsonl acts as the parallel metadata index (same row order)
"""
import hashlib
import json
import numpy as np
from pathlib import Path

from src import config

PROCESSED_DIR = Path(__file__).parents[2] / "data" / "processed"
EMBED_FILE = Path(__file__).parents[2] / "data" / "processed" / "embeddings.npy"

CHUNKS_FILE = PROCESSED_DIR / "chunks.jsonl"

BATCH_SIZE = 8
MAX_SEQ_LEN = 2048 # ~8000 chars; truncates oversized SEBI PDF chunks

def run() -> None:
    if not CHUNKS_FILE.exists():
        raise FileNotFoundError(f"Run chunk.py first: {CHUNKS_FILE}")
    
    chunk_bytes = CHUNKS_FILE.read_bytes()
    chunks = [json.loads(line) for line in chunk_bytes.decode("utf-8").splitlines()]
    texts = [f"{chunk['title']}\n{chunk['text']}" for chunk in chunks]
    print(f"Embedding {len(texts)} chunks with {config.MODEL_ID}")

    # Warn if any chunk will be truncated
    long = sum(1 for t in texts if len(t) // 4 > MAX_SEQ_LEN)
    if long:
        print(f"  ⚠  {long} chunk(s) exceed {MAX_SEQ_LEN} tokens and will be truncated")

    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(config.MODEL_ID)
    model.max_seq_length = MAX_SEQ_LEN
    embeddings = model.encode_document(
        texts,
        batch_size=BATCH_SIZE,
        show_progress_bar=True,
        normalize_embeddings=True,
        convert_to_numpy=True
    )

    np.save(EMBED_FILE, embeddings.astype("float32"))
    metadata = {
        "chunks_sha256": hashlib.sha256(chunk_bytes).hexdigest(),
        "model_id": config.MODEL_ID,
        "row_count": len(embeddings),
        "input_format": config.EMBEDDING_INPUT_FORMAT,
    }
    EMBED_FILE.with_suffix(".meta.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"Done. Shape: {embeddings.shape} -> {EMBED_FILE} ")


if __name__ == "__main__":
    run()
