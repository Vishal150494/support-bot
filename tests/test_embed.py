import sys
from types import SimpleNamespace

import numpy as np

from src.embed import embed


def test_embedding_applies_configured_model_and_sequence_limit(tmp_path, monkeypatch):
    class FakeModel:
        def __init__(self, model_id):
            assert model_id == "test-model"

        def encode_document(self, texts, **kwargs):
            assert self.max_seq_length == 2048
            assert texts == ["test chunk"]
            return np.array([[1, 0]])

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=FakeModel))
    monkeypatch.setattr(embed.config, "MODEL_ID", "test-model")
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text('{"text": "test chunk"}\n', encoding="utf-8")
    output = tmp_path / "embeddings.npy"
    monkeypatch.setattr(embed, "CHUNKS_FILE", chunks)
    monkeypatch.setattr(embed, "EMBED_FILE", output)
    embed.run()
    assert np.load(output).tolist() == [[1, 0]]
