import sys
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace

import pytest
from huggingface_hub.errors import LocalEntryNotFoundError

from src.retrieval import retriever


def test_concurrent_first_searches_share_one_model(monkeypatch):
    starts = Barrier(10)
    loads = []

    class Model:
        def __init__(self, model_id, *, local_files_only):
            loads.append(model_id)
            time.sleep(0.1)

    def get_model():
        starts.wait(timeout=5)
        return retriever._get_model()

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=Model))
    monkeypatch.setattr(retriever, "_model", None)
    with ThreadPoolExecutor(max_workers=10) as pool:
        models = list(pool.map(lambda _: get_model(), range(10)))

    assert len(loads) == 1
    assert all(model is models[0] for model in models)


@pytest.mark.parametrize("cached", [True, False])
def test_model_uses_cache_before_considering_download(monkeypatch, cached):
    attempts = []
    model = object()

    def load(model_id, *, local_files_only):
        attempts.append(local_files_only)
        if local_files_only and not cached:
            raise LocalEntryNotFoundError("cache miss")
        return model

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=load))
    monkeypatch.setattr(retriever, "_model", None)
    assert retriever._get_model() is model
    assert attempts == ([True] if cached else [True, False])
