from types import SimpleNamespace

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
