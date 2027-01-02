"""Cloudflare structured-output backup client."""

import copy
import json
import logging
import os
import re
from pathlib import Path

import requests
from dotenv import dotenv_values

from src.generation.llm import InvalidReply, LLMError, ModelUnavailable, QuotaExceeded

_LOGGER = logging.getLogger(__name__)
_URL = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions"
_TEMPORARY_STATUSES = (408, 500, 502, 503, 504)


def _strict_schema(schema):
    schema = copy.deepcopy(schema)

    def update(value):
        if isinstance(value, dict):
            value.pop("default", None)
            properties = value.get("properties")
            if isinstance(properties, dict):
                value["required"] = list(properties)
                value["additionalProperties"] = False
            for child in value.values():
                update(child)
        elif isinstance(value, list):
            for child in value:
                update(child)

    update(schema)
    return schema


class CloudflareLLM:
    def __init__(self):
        settings = dotenv_values(Path(__file__).resolve().parents[2] / ".env")
        account = os.environ.get("CLOUDFLARE_ACCOUNT_ID") or settings.get("CLOUDFLARE_ACCOUNT_ID")
        token = os.environ.get("CLOUDFLARE_API_TOKEN") or settings.get("CLOUDFLARE_API_TOKEN")
        if not account or not token:
            raise LLMError("Cloudflare is missing its credentials")
        if not re.fullmatch(r"[0-9a-fA-F]{32}", account):
            raise LLMError("Cloudflare account id is invalid")
        self.url = _URL.format(account=account)
        self.token = token

    def generate_document_json(self, *, model, system, prompt, schema) -> dict:
        return self._generate(system=system, prompt=prompt, schema=schema, timeout=60)

    def generate_json(self, *, model, system, prompt, schema, document=False) -> dict:
        return self._generate(system=system, prompt=prompt, schema=schema, timeout=60 if document else 30)

    def _generate(self, *, system, prompt, schema, timeout):
        body = {
            "model": "@cf/openai/gpt-oss-120b",
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "reasoning_effort": "low",
            "max_tokens": 6000,
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "response", "strict": True, "schema": _strict_schema(schema),
            }},
        }
        try:
            response = requests.post(
                self.url, headers={"Authorization": f"Bearer {self.token}"}, json=body,
                timeout=timeout, allow_redirects=False,
            )
        except (requests.Timeout, requests.ConnectionError) as error:
            _LOGGER.warning("Cloudflare request failed: %s", type(error).__name__)
            raise ModelUnavailable("Cloudflare is temporarily unavailable") from None
        except requests.RequestException as error:
            _LOGGER.warning("Cloudflare request failed: %s", type(error).__name__)
            raise LLMError("Cloudflare request failed") from None

        status = response.status_code
        try:
            result = response.json()
        except (ValueError, requests.JSONDecodeError):
            result = None
        codes = [item.get("code") for item in (result or {}).get("errors", [])
                 if isinstance(item, dict) and isinstance(item.get("code"), int)] if isinstance(result, dict) else []
        _LOGGER.warning("Cloudflare response status=%s error_codes=%s", status, codes) if status != 200 else None
        if status == 429:
            if 3036 in codes:
                raise QuotaExceeded("Cloudflare quota exhausted") from None
            raise ModelUnavailable("Cloudflare is temporarily unavailable") from None
        if status in _TEMPORARY_STATUSES:
            raise ModelUnavailable("Cloudflare is temporarily unavailable") from None
        if status != 200:
            raise LLMError("Cloudflare request failed") from None
        try:
            choice = result["choices"][0]
            if choice["finish_reason"] != "stop":
                raise ValueError
            payload = json.loads(choice["message"]["content"])
            if not isinstance(payload, dict):
                raise ValueError
            return payload
        except (KeyError, IndexError, TypeError, ValueError):
            _LOGGER.warning("Cloudflare returned an invalid structured response status=%s", status)
            raise InvalidReply("Cloudflare returned invalid structured data") from None
