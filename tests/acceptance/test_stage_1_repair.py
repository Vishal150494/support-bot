import subprocess
import sys

import chromadb
import numpy as np
import pytest

from helpers_acceptance import ROOT, words

pytestmark = pytest.mark.stage(1)


class FakeEmbedder:
    def encode_query(self, queries, **_):
        return np.array([[1.0, 0.0]] * len(queries), dtype="float32")


def test_search_returns_chunk_id(tmp_path, monkeypatch):
    from src import config
    from src.retrieval import retriever

    client = chromadb.PersistentClient(path=str(tmp_path))
    collection = client.get_or_create_collection(config.COLLECTION_NAME, metadata={"hnsw:space": "cosine"})
    meta = {"source_domain": "amfi", "source_category": "x", "source_url": "https://example.test", "title": "T"}
    collection.add(ids=["near", "far"], embeddings=[[1.0, 0.0], [0.0, 1.0]],
                   documents=["near text", "far text"], metadatas=[meta, meta])
    monkeypatch.setattr(config, "DB_DIR", tmp_path)
    monkeypatch.setattr(retriever, "_get_model", FakeEmbedder)

    hits = retriever.search_text("anything", n_results=2)

    assert [h["chunk_id"] for h in hits] == ["near", "far"]
    assert set(hits[0]) == {"text", "chunk_id", "source_domain", "source_category", "source_url", "title", "score"}


def test_retriever_imports_without_torch_or_a_real_stdout():
    code = (
        "import sys, io; sys.stdout = io.StringIO(); sys.modules['sentence_transformers'] = None\n"
        "import src.retrieval.retriever"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_long_answer_keeps_its_question():
    from src.ingestion import chunk as c

    question = "How long does a blue order last?"
    paragraphs = [" ".join(f"p{p}w{i}" for i in range(250)) for p in range(4)]
    pieces = c.split_into_chunks(question + "\n" + "\n\n".join(paragraphs))

    assert len(pieces) > 1
    assert all(p.startswith(question) for p in pieces)
    assert all(c._tokens(p) <= c.CHUNK_TOKENS for p in pieces)


@pytest.mark.parametrize("intro", ["", "Charges are listed here.\n\n"])
def test_long_table_repeats_its_header(intro):
    from src.ingestion import chunk as c

    header = "Segment | Charge | Applies to"
    rows = [f"segment{i} | {i} rupees | both sides of trade{i}" for i in range(150)]
    pieces = c.split_into_chunks(intro + "\n".join([header, *rows]))

    with_rows = [p for p in pieces if " rupees | " in p]
    assert len(with_rows) > 1
    for piece in with_rows:
        lines = piece.splitlines()
        first_row = next(i for i, line in enumerate(lines) if " rupees | " in line)
        assert lines[first_row - 1] == header
    assert all(sum(row in p.splitlines() for p in pieces) >= 1 for row in rows)
    assert all(c._tokens(p) <= c.CHUNK_TOKENS + c.OVERLAP_TOKENS for p in pieces)


def test_chunking_loses_no_words_and_respects_the_limit():
    from src.ingestion import chunk as c

    text = "\n\n".join(" ".join(f"s{s}w{i}" for i in range(90)) + "." for s in range(30))
    pieces = c.split_into_chunks(text)

    assert set(words(text)) <= set(words(" ".join(pieces)))
    assert all(c._tokens(p) <= c.CHUNK_TOKENS + c.OVERLAP_TOKENS for p in pieces)


def test_old_package_name_is_gone():
    assert not (ROOT / "src" / "retieval").exists()
