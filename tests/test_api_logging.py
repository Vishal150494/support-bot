import asyncio
import logging

import httpx

from src.api.main import create_app
from src.api.settings import Settings


def test_unexpected_error_logs_only_safe_diagnostics(tmp_path, caplog):
    class Model:
        def generate_json(self, **kwargs):
            raise RuntimeError("private provider response")

    def search(query, n_results):
        return [{
            "chunk_id": "sample", "title": "Guide", "text": "An invented fact.",
            "source_url": "https://example.test/guide", "source_domain": "zerodha",
        }]

    app = create_app(llm=Model(), search=search, settings=Settings(database_path=tmp_path / "app.sqlite3"))

    async def run():
        transport = httpx.ASGITransport(app=app, client=("203.0.113.7", 1))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post("/api/ask", json={"question": "private question text"},
                                     headers={"Cookie": "support_visitor=" + "a" * 64})

    with caplog.at_level(logging.ERROR, logger="src.api.main"):
        reply = asyncio.run(run())

    assert reply.status_code == 502
    assert reply.json() == {"message": "Support couldn’t complete your request. Please try again."}
    record, = [entry for entry in caplog.records if entry.name == "src.api.main"]
    message = record.getMessage()
    assert "RuntimeError" in message and "/api/ask" in message and "generate_json" in message
    assert record.exc_info is None and record.stack_info is None
    assert not any(value in caplog.text for value in (
        "private provider response", "private question text", "203.0.113.7", "a" * 64,
    ))
