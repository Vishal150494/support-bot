from threading import Event

from fastapi.testclient import TestClient

from src.api import main
from src.api.settings import Settings
from src.retrieval import default, retriever


def test_only_real_app_warms_model_and_first_query_can_retry(tmp_path, monkeypatch, caplog):
    attempted = Event()
    calls = []

    def load():
        calls.append(1)
        if len(calls) == 1:
            attempted.set()
            raise RuntimeError("raw initialization error")

    def search(query, n_results):
        retriever._get_model()
        return []

    settings = Settings(database_path=tmp_path / "test.sqlite3")
    monkeypatch.setattr(main, "Settings", lambda: settings)
    monkeypatch.setattr(main, "dotenv_values", lambda path: {})
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.setattr(main, "GeminiLLM", lambda: None)
    monkeypatch.setattr(default, "search", search)
    monkeypatch.setattr(retriever, "_get_model", load)

    with TestClient(main.create_app(llm=None, search=lambda *args: [], settings=settings)):
        assert not attempted.is_set()
    with TestClient(main.create_default_app()) as client:
        assert attempted.wait(timeout=3)
        assert client.post("/api/ask", json={"question": "What is a SIP?"}).status_code == 200
    assert len(calls) == 2
    assert "RuntimeError" in caplog.text and "raw initialization error" not in caplog.text
