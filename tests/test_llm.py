import logging
from types import SimpleNamespace

import httpx2
import pytest


def test_retries_temporary_provider_errors_but_sanitizes_quota(monkeypatch):
    from src.generation import llm

    calls = []

    def generate(**kwargs):
        calls.append(kwargs)
        if len(calls) < 3:
            raise llm.errors.APIError(503, {"error": {"message": "private provider detail"}})
        if len(calls) == 4:
            raise llm.errors.APIError(429, {"error": {"message": "private provider detail"}})
        return SimpleNamespace(text='{"ok": true}')

    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)
    monkeypatch.setattr(llm.genai, "Client", lambda **kwargs: SimpleNamespace(
        models=SimpleNamespace(generate_content=generate)
    ))
    model = llm.GeminiLLM()
    request = {"model": "fake", "system": "system", "prompt": "question", "schema": {"type": "object"}}
    assert model.generate_json(**request) == {"ok": True}
    assert len(calls) == 3
    assert calls[0]["config"].response_json_schema == {"type": "object"}
    with pytest.raises(llm.QuotaExceeded) as failure:
        model.generate_json(**request)
    assert len(calls) == 4
    assert "private provider detail" not in str(failure.value)


@pytest.mark.parametrize("error_type", [httpx2.ReadTimeout, httpx2.ConnectError])
def test_real_sdk_transport_errors_retry_with_safe_logs(monkeypatch, caplog, error_type):
    from src.generation import llm

    calls = []

    def generate(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            raise error_type("raw provider message")
        return SimpleNamespace(text='{"ok": true}')

    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)
    monkeypatch.setattr(llm.genai, "Client", lambda **kwargs: SimpleNamespace(
        models=SimpleNamespace(generate_content=generate)
    ))
    with caplog.at_level(logging.WARNING):
        assert llm.GeminiLLM().generate_json(
            model=llm.SMALL_MODEL, system="system", prompt="private prompt", schema={"type": "object"},
        ) == {"ok": True}
    assert len(calls) == 2
    assert calls[0]["config"].http_options.timeout == 20_000
    assert error_type.__name__ in caplog.text and llm.SMALL_MODEL in caplog.text
    assert "raw provider message" not in caplog.text and "private prompt" not in caplog.text


def test_documents_fall_back_once_with_the_document_timeout(monkeypatch, caplog):
    from src.documents.writer import write_document
    from src.generation import llm

    calls = []

    def generate(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            raise httpx2.ReadTimeout("raw provider message")
        return SimpleNamespace(text='{"answerable":true,"refusal_reason":null,"title":"Title","sections":"bad"}')

    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(llm.genai, "Client", lambda **kwargs: SimpleNamespace(
        models=SimpleNamespace(generate_content=generate)
    ))
    chunk = {"chunk_id": "c1", "text": "Example fact.", "title": "Guide",
             "source_url": "https://example.test/guide", "source_domain": "zerodha"}
    with caplog.at_level(logging.WARNING), pytest.raises(llm.LLMError, match="invalid document"):
        write_document("Make me a PDF", format="pdf", question=None, answer=None,
                       llm=llm.GeminiLLM(), search=lambda query, n_results: [chunk])
    assert [call["model"] for call in calls] == [llm.STRONG_MODEL, llm.SMALL_MODEL]
    assert all(call["config"].http_options.timeout == 60_000 for call in calls)
    assert calls[0]["config"].thinking_config.thinking_level == "LOW"
    assert "sections" in caplog.text and "raw provider message" not in caplog.text
