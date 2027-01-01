import hashlib
import json

import chromadb
import numpy as np
import pytest

from src import config
from src.embed import vector_store
from src.retrieval import hybrid, retriever


def test_verified_load_rejects_mismatched_chunks_and_replaces_old_index(tmp_path, monkeypatch):
    db_dir = tmp_path / "chroma"
    chunks = tmp_path / "chunks.jsonl"
    embeddings = tmp_path / "embeddings.npy"
    monkeypatch.setattr(config, "DB_DIR", db_dir)
    monkeypatch.setattr(vector_store, "CHUNKS_FILE", chunks)
    monkeypatch.setattr(vector_store, "EMBED_FILE", embeddings)
    client = chromadb.PersistentClient(path=str(db_dir))
    client.create_collection(config.COLLECTION_NAME).add(ids=["old"], embeddings=[[1.0]])
    chunk = {
        "chunk_id": "new", "text": "Fresh record", "source_url": "https://example.test",
        "source_domain": "sebi", "source_category": "test", "title": "Example",
        "fetched_at": "2026-06-01T00:00:00+00:00",
        "alternate_urls": ["https://example.test/copy", "https://example.test/other"],
    }
    chunks.write_text(json.dumps(chunk) + "\n", encoding="utf-8")
    np.save(embeddings, np.ones((1, 1024), dtype=np.float32))
    digest = hashlib.sha256(chunks.read_bytes()).hexdigest()
    metadata = {"chunks_sha256": "different", "model_id": config.MODEL_ID, "row_count": 1}
    metadata_path = embeddings.with_suffix(".meta.json")
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    with pytest.raises(ValueError, match="do not match"):
        vector_store.build(verify=True)
    assert client.get_collection(config.COLLECTION_NAME).get()["ids"] == ["old"]

    metadata["chunks_sha256"] = digest
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    with pytest.raises(ValueError, match="do not match"):
        vector_store.build(verify=True)
    metadata_path.write_text(json.dumps({**metadata, "input_format": "title_newline_text"}), encoding="utf-8")
    vector_store.build(verify=True)
    result = client.get_collection(config.COLLECTION_NAME).get()
    assert result["ids"] == ["new"]
    assert result["metadatas"][0]["fetched_at"] == chunk["fetched_at"]
    assert result["metadatas"][0]["alternate_urls"] == chunk["alternate_urls"]
    assert result["documents"] == [chunk["text"]]

    class FakeModel:
        def encode_query(self, queries, **kwargs):
            return np.ones((len(queries), 1024), dtype=np.float32)

    monkeypatch.setattr(retriever, "_get_model", FakeModel)
    for search in (retriever.search_text, hybrid.search):
        assert search("Fresh", n_results=1)[0]["alternate_urls"] == chunk["alternate_urls"]
