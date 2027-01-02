"""Order model requests across Gemini and the optional backup."""

import threading
import time

from src.api.limits import ServiceBusy
from src.generation.llm import GeminiLLM, LLMError, ModelUnavailable, QuotaExceeded, STRONG_MODEL


class ModelServices:
    def __init__(self, gemini, limits, *, backup=None, pause_seconds=120):
        self.gemini = gemini
        self.backup = backup
        self.limits = limits
        self.pause_seconds = pause_seconds
        self._paused_until = {}
        self._lock = threading.Lock()

    def generate_json(self, **kwargs):
        return self._generate("generate_json", kwargs)

    def generate_document_json(self, **kwargs):
        return self._generate("generate_document_json", kwargs)

    def _key(self, service, model):
        return f"gemini:{model}" if service is self.gemini else "backup"

    def _paused(self, service, model):
        key = self._key(service, model)
        with self._lock:
            until = self._paused_until.get(key, 0)
            if until <= time.monotonic():
                self._paused_until.pop(key, None)
                return False
            return True

    def _pause(self, service, model):
        key = self._key(service, model)
        with self._lock:
            self._paused_until[key] = time.monotonic() + self.pause_seconds

    def _call(self, service, method, kwargs):
        generate = getattr(service, method, None) or service.generate_json
        if service is self.gemini and isinstance(service, GeminiLLM):
            return generate(**kwargs, before_attempt=self.limits.model)
        if service is self.gemini:
            self.limits.model(kwargs["model"])
        return generate(**kwargs)

    def _generate(self, method, kwargs):
        if kwargs["model"] == STRONG_MODEL:
            if self._paused(self.gemini, kwargs["model"]):
                raise ModelUnavailable("Gemini is temporarily unavailable") from None
            try:
                return self._call(self.gemini, method, kwargs)
            except ServiceBusy:
                raise ModelUnavailable("Gemini is temporarily unavailable") from None
            except (ModelUnavailable, QuotaExceeded):
                self._pause(self.gemini, kwargs["model"])
                raise

        services = [self.gemini] + ([self.backup] if self.backup is not None else [])
        services.sort(key=lambda service: self._paused(service, kwargs["model"]))
        last_error = None
        unavailable = False
        for service in services:
            try:
                return self._call(service, method, kwargs)
            except (LLMError, ServiceBusy) as error:
                last_error = error
                unavailable |= isinstance(error, ModelUnavailable)
                if isinstance(error, (ModelUnavailable, QuotaExceeded)):
                    self._pause(service, kwargs["model"])
        if unavailable:
            raise ModelUnavailable("All model services are temporarily unavailable") from None
        raise last_error
