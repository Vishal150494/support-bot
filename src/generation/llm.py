"""Gemini structured output with bounded retries and sanitized errors."""

import json
import os
import time
from pathlib import Path

import httpx
from dotenv import dotenv_values
from google import genai
from google.genai import errors, types

SMALL_MODEL = "gemini-3.5-flash-lite"
STRONG_MODEL = "gemini-3.8-flash"


class LLMError(Exception):
    """A model request failed or returned invalid data."""


class QuotaExceeded(LLMError):
    """The model's quota is exhausted."""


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

    def generate_json(self, *, model, system, prompt, schema, before_attempt=None) -> dict:
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_json_schema=schema,
        )
        for attempt in range(self.attempts):
            if before_attempt is not None:
                before_attempt(model)
            try:
                response = self.client.models.generate_content(model=model, contents=prompt, config=config)
                payload = json.loads(response.text or "")
                if not isinstance(payload, dict):
                    raise LLMError("Gemini returned invalid structured data")
                return payload
            except errors.APIError as error:
                if error.code == 429:
                    raise QuotaExceeded("Gemini quota exhausted") from None
                if error.code not in (408, 500, 502, 503, 504):
                    raise LLMError("Gemini request failed") from None
            except (httpx.TimeoutException, httpx.NetworkError):
                pass
            except (TypeError, ValueError):
                raise LLMError("Gemini returned invalid structured data") from None
            except Exception:
                raise LLMError("Gemini request failed") from None
            if attempt + 1 < self.attempts:
                time.sleep(2 ** attempt)
        raise LLMError("Gemini was temporarily unavailable")
