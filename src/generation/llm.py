"""Gemini structured output with bounded retries and sanitized errors."""

import json
import logging
import os
import time
from pathlib import Path

import httpx2
from dotenv import dotenv_values
from google import genai
from google.genai import errors, types
from pydantic import ValidationError

SMALL_MODEL = "gemini-3.5-flash-lite"
STRONG_MODEL = "gemini-3.8-flash"
_LOGGER = logging.getLogger(__name__)


class LLMError(Exception):
    """A model request failed or returned invalid data."""


class QuotaExceeded(LLMError):
    """The model's quota is exhausted."""


class ModelUnavailable(LLMError):
    """The model is temporarily unavailable."""


class InvalidReply(LLMError):
    """Gemini replied with invalid structured data."""


def validate_reply(schema, payload, *, model, kind):
    try:
        return schema.model_validate(payload, strict=True)
    except ValidationError as error:
        fields = [".".join(map(str, item["loc"])) or "<root>" for item in error.errors(include_input=False)]
        _LOGGER.warning("Gemini %s invalid %s fields: %s", model, kind, ", ".join(fields))
        raise InvalidReply(f"The model returned an invalid {kind}") from None


def _log_failure(model, error, started):
    status = error.code if isinstance(error, errors.APIError) else None
    _LOGGER.warning("Gemini %s attempt failed: %s status=%s elapsed=%.2fs",
                    model, type(error).__name__, status, time.monotonic() - started)


class GeminiLLM:
    def __init__(self, *, attempts=3):
        self.attempts = min(max(attempts, 1), 3)
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            key = dotenv_values(Path(__file__).resolve().parents[2] / ".env").get("GEMINI_API_KEY")
        if not key:
            raise LLMError("Gemini is missing its API key")
        try:
            self.client = genai.Client(
                api_key=key,
                http_options=types.HttpOptions(timeout=20_000, retry_options=types.HttpRetryOptions(attempts=1)),
            )
        except Exception:
            raise LLMError("Could not initialize Gemini") from None

    def generate_document_json(self, **kwargs) -> dict:
        return self.generate_json(**kwargs, document=True)

    def generate_json(self, *, model, system, prompt, schema, before_attempt=None, document=False) -> dict:
        single = document or model == STRONG_MODEL
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_json_schema=schema,
            http_options=types.HttpOptions(timeout=60_000 if single else 20_000,
                                           retry_options=types.HttpRetryOptions(attempts=1)),
            thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW) if model == STRONG_MODEL else None,
        )
        attempts = 1 if single else self.attempts
        for attempt in range(attempts):
            if before_attempt is not None:
                before_attempt(model)
            started = time.monotonic()
            try:
                response = self.client.models.generate_content(model=model, contents=prompt, config=config)
            except errors.APIError as error:
                _log_failure(model, error, started)
                if error.code == 429:
                    raise QuotaExceeded("Gemini quota exhausted") from None
                if error.code not in (408, 500, 502, 503, 504):
                    raise LLMError("Gemini request failed") from None
            except (httpx2.TimeoutException, httpx2.NetworkError) as error:
                _log_failure(model, error, started)
            except Exception as error:
                _log_failure(model, error, started)
                raise LLMError("Gemini request failed") from None
            else:
                try:
                    payload = json.loads(response.text or "")
                    if not isinstance(payload, dict):
                        raise TypeError
                except (TypeError, ValueError) as error:
                    _log_failure(model, error, started)
                    _LOGGER.warning("Gemini %s invalid structured response field: <root>", model)
                    raise InvalidReply("Gemini returned invalid structured data") from None
                return payload
            if attempt + 1 < attempts:
                time.sleep(2 ** attempt)
        raise ModelUnavailable("Gemini was temporarily unavailable") from None
