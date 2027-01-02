import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from src.embed import embed


def test_embedding_applies_configured_model_and_sequence_limit(tmp_path, monkeypatch):
    class FakeModel:
        def __init__(self, model_id):
            assert model_id == "test-model"

        def encode_document(self, texts, **kwargs):
            assert self.max_seq_length == 2048
            assert texts == ["Example title\ntest chunk"]
            return np.array([[1, 0]])

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=FakeModel))
    monkeypatch.setattr(embed.config, "MODEL_ID", "test-model")
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text('{"title": "Example title", "text": "test chunk"}\n', encoding="utf-8")
    output = tmp_path / "embeddings.npy"
    monkeypatch.setattr(embed, "CHUNKS_FILE", chunks)
    monkeypatch.setattr(embed, "EMBED_FILE", output)
    embed.run()
    assert np.load(output).tolist() == [[1, 0]]
    assert json.loads(output.with_suffix(".meta.json").read_text(encoding="utf-8"))["input_format"] == "title_newline_text"


def test_colab_embeds_titles_and_writes_the_format(tmp_path, monkeypatch):
    class FakeModel:
        def __init__(self, model_id):
            pass

        def encode_document(self, texts, **kwargs):
            assert texts == ["Example title\nSecond piece of the answer."]
            return np.array([[1, 0]])

    path = Path(__file__).resolve().parents[1] / "notebooks" / "embed_colab.ipynb"
    cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
    source = next("".join(cell["source"]) for cell in cells if "encode_document" in "".join(cell["source"]))
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text('{"title": "Example title", "text": "Second piece of the answer."}\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PYTORCH_CUDA_ALLOC_CONF", "")
    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=FakeModel))
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False)))
    exec(compile(source, str(path), "exec"), {"chunks_path": str(chunks)})
    metadata = json.loads((tmp_path / "embeddings.meta.json").read_text(encoding="utf-8"))
    assert metadata["input_format"] == "title_newline_text"
