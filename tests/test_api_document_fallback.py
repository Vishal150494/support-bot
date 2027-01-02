import asyncio

import httpx

from src.api.main import create_app
from src.api.settings import Settings
from src.generation.llm import LLMError


def test_document_uses_backup_when_gemini_daily_limit_is_reached(tmp_path):
    calls = []
    chunk = {
        "chunk_id": "c1", "title": "SIP guide", "text": "A SIP invests regularly.",
        "source_url": "https://example.test/sip", "source_domain": "zerodha",
    }

    class Gemini:
        def generate_json(self, **kwargs):
            calls.append(("gemini", kwargs["model"]))
            return {
                "answerable": True, "refusal_reason": "none",
                "answer_segments": [{"text": "A SIP invests regularly.", "chunk_ids": ["c1"]}],
                "file_request": "none",
            }

    class Backup:
        def generate_json(self, **kwargs):
            calls.append(("backup", kwargs["model"]))
            return {
                "answerable": True, "refusal_reason": "none", "title": "SIP guide",
                "sections": [{"heading": "SIP basics", "paragraphs": [
                    {"text": "A SIP invests regularly.", "chunk_ids": ["c1"]},
                ], "table": None}],
            }

    app = create_app(
        llm=Gemini(), backup=Backup(), search=lambda query, n_results: [chunk],
        settings=Settings(database_path=tmp_path / "app.sqlite3", requests_per_day=1),
    )

    async def ask_twice():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            answer = await client.post("/api/ask", json={"question": "What is a SIP?"})
            assert answer.status_code == 200
            result = await client.post("/api/ask", json={
                "question": "Put this in a PDF", "previous_answer_id": answer.json()["answer_id"],
            })
            return result

    result = asyncio.run(ask_twice())
    assert result.status_code == 200
    assert result.json()["status"] == "written"
    assert calls == [("gemini", "gemini-3.5-flash-lite"), ("backup", "gemini-3.5-flash-lite")]


def test_backup_out_of_scope_refusal_gets_one_more_document_attempt(tmp_path):
    calls = []
    chunk = {
        "chunk_id": "c1", "title": "SIP guide", "text": "A SIP invests regularly.",
        "source_url": "https://example.test/sip", "source_domain": "zerodha",
    }

    class Gemini:
        def generate_json(self, **kwargs):
            if "answer_segments" in str(kwargs["schema"]):
                return {
                    "answerable": True, "refusal_reason": "none",
                    "answer_segments": [{"text": "A SIP invests regularly.", "chunk_ids": ["c1"]}],
                    "file_request": "none",
                }
            raise LLMError("Gemini unavailable")

    class Backup:
        def generate_json(self, **kwargs):
            calls.append(kwargs["model"])
            if len(calls) == 1:
                return {"answerable": False, "refusal_reason": "out_of_scope", "title": "", "sections": []}
            return {
                "answerable": True, "refusal_reason": "none", "title": "SIP guide",
                "sections": [{"heading": "SIP basics", "paragraphs": [
                    {"text": "A SIP invests regularly.", "chunk_ids": ["c1"]},
                ], "table": None}],
            }

    app = create_app(
        llm=Gemini(), backup=Backup(), search=lambda query, n_results: [chunk],
        settings=Settings(database_path=tmp_path / "app.sqlite3"),
    )

    async def ask_twice():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            answer = await client.post("/api/ask", json={"question": "What is a SIP?"})
            result = await client.post("/api/ask", json={
                "question": "Put this in a Word document",
                "previous_answer_id": answer.json()["answer_id"],
            })
            return result

    result = asyncio.run(ask_twice())
    assert result.status_code == 200
    assert result.json()["status"] == "written"
    assert calls == ["gemini-3.5-flash-lite", "gemini-3.5-flash-lite"]
