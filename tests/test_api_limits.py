import asyncio
from concurrent.futures import ThreadPoolExecutor
import sqlite3

import httpx
import pytest

from src.generation.llm import QuotaExceeded


def test_personal_count_is_returned_once_for_its_original_day(tmp_path, monkeypatch):
    from src.api import limits as limits_module
    from src.api.limits import Limits
    from src.api.settings import Settings

    current = [50 * 86_400]
    monkeypatch.setattr(limits_module.time, "time", lambda: current[0])
    limits = Limits(Settings(database_path=tmp_path / "limits.sqlite3"))
    visitor, address = "visitor", "203.0.113.1"
    first = limits.question(visitor, address)
    limits.question(visitor, address)
    current[0] += 86_400
    limits.question(visitor, address)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(limits.return_personal, [first] * 4))

    with sqlite3.connect(limits.settings.database_path) as db:
        rows = db.execute(
            "SELECT day, count FROM caps WHERE subject IN (?, ?) ORDER BY day, subject",
            (visitor, limits._address_digest(address)),
        ).fetchall()
    assert [row[1] for row in rows] == [1, 1, 1, 1]
    assert {row[0] for row in rows} == {50, 51}


def test_model_and_address_limits_share_database_across_restarts(tmp_path):
    from src.api.limits import Limits, PersonalLimit
    from src.api.settings import Settings
    from src.generation.llm import SMALL_MODEL, STRONG_MODEL

    settings = Settings(
        database_path=tmp_path / "limits.sqlite3",
        requests_per_minute=10,
        strong_requests_per_day=1,
        questions_per_address_per_day=1,
    )
    first = Limits(settings)
    first.question("visitor-a", "203.0.113.1")
    first.model(STRONG_MODEL)
    restarted = Limits(settings)
    with pytest.raises(PersonalLimit):
        restarted.question("visitor-b", "203.0.113.1")
    with pytest.raises(QuotaExceeded):
        restarted.model(STRONG_MODEL)
    restarted.model(SMALL_MODEL)


def test_document_address_cap_and_visitor_cap_are_atomic(tmp_path):
    from src.api.main import create_app
    from src.api.settings import Settings

    assert Settings().documents_per_address_per_day == 30
    settings = Settings(database_path=tmp_path / "app.sqlite3", documents_per_visitor_per_day=1,
                        documents_per_address_per_day=1)
    app = create_app(llm=None, search=lambda query, n_results: [], settings=settings)

    async def post(visitor, address):
        transport = httpx.ASGITransport(app=app, client=(address, 1))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return (await client.post("/api/ask", json={"question": "Make this a PDF"},
                                      headers={"Cookie": f"support_visitor={visitor * 64}"})).status_code

    async def run():
        a, b = "203.0.113.1", "203.0.113.2"
        assert await post("a", a) == 200
        assert await post("a", b) == 429
        assert await post("b", a) == 429
        assert await post("b", b) == 200
        assert await post("c", b) == 429

    asyncio.run(run())
