"""Shared fakes and samples for the acceptance tests."""

import re
from pathlib import Path

ROOT = Path(__file__).parents[2]
SMALL, STRONG = "gemini-3.5-flash-lite", "gemini-3.8-flash"


def chunk(chunk_id, text, title="Sample article"):
    return {
        "chunk_id": chunk_id, "text": text, "title": title, "score": 0.9,
        "source_domain": "zerodha", "source_category": "general",
        "source_url": f"https://example.test/{chunk_id}",
    }


CHUNKS = [
    chunk("c1", "A blue order waits until its price is reached.", "Blue orders"),
    chunk("c2", "A blue order expires after 90 days.", "Blue order expiry"),
]


class FakeLLM:
    """Stands in for the model. `replies` is a list used in order, or a function of the call."""

    def __init__(self, replies):
        self.replies, self.calls = replies, []

    def generate_json(self, *, model, system, prompt, schema):
        call = {"model": model, "system": system, "prompt": prompt, "schema": schema}
        self.calls.append(call)
        if callable(self.replies):
            return self.replies(call)
        return self.replies[len(self.calls) - 1]


def answered(text="A blue order expires after 90 days.", ids=("c2",)):
    return {"answerable": True, "refusal_reason": "none",
            "answer_segments": [{"text": text, "chunk_ids": list(ids)}]}


def written(title="Blue orders", text="A blue order expires after 90 days.", ids=("c2",), table=None, **extra):
    paragraph = {"text": text, "chunk_ids": list(ids), **extra}
    return {"answerable": True, "refusal_reason": "none", "title": title,
            "sections": [{"heading": "Validity", "paragraphs": [paragraph], "table": table}]}


def refused(reason):
    return {"answerable": False, "refusal_reason": reason, "answer_segments": []}


def search_returning(chunks):
    def search(query, n_results=5):
        return [dict(c) for c in chunks[:n_results]]
    return search


def words(text):
    return re.findall(r"\w+", text)
