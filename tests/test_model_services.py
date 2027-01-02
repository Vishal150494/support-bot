from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock

import pytest

from src.api.limits import ServiceBusy
from src.generation.llm import ModelUnavailable, SMALL_MODEL
from src.generation.services import ModelServices


class Limits:
    def model(self, model):
        pass


def test_busy_services_do_not_change_the_last_error_to_unavailable():
    class Busy:
        def generate_json(self, **kwargs):
            raise ServiceBusy

    services = ModelServices(Busy(), Limits(), backup=Busy())
    with pytest.raises(ServiceBusy):
        services.generate_json(model=SMALL_MODEL, system="", prompt="", schema={})


def test_paused_gemini_is_skipped_by_simultaneous_backup_requests():
    class Gemini:
        calls = 0

        def generate_json(self, **kwargs):
            self.calls += 1
            raise ModelUnavailable("down")

    entered = Event()
    lock = Lock()

    class Backup:
        calls = 0

        def generate_json(self, **kwargs):
            with lock:
                self.calls += 1
                if self.calls == 6:
                    entered.set()
                concurrent = self.calls > 1
            assert not concurrent or entered.wait(2)
            return {"ok": True}

    gemini, backup = Gemini(), Backup()
    services = ModelServices(gemini, Limits(), backup=backup, pause_seconds=60)
    request = {"model": SMALL_MODEL, "system": "", "prompt": "", "schema": {}}
    assert services.generate_json(**request) == {"ok": True}
    with ThreadPoolExecutor(max_workers=5) as pool:
        replies = list(pool.map(lambda _: services.generate_json(**request), range(5)))
    assert replies == [{"ok": True}] * 5
    assert gemini.calls == 1 and backup.calls == 6


def test_default_app_reads_no_dotenv_in_factory_tests(monkeypatch):
    from src.api import main

    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.setattr(main, "dotenv_values", lambda path: {})
    monkeypatch.setattr(main, "GeminiLLM", lambda **kwargs: ("gemini", kwargs))
    monkeypatch.setattr(main, "CloudflareLLM", lambda: "backup")
    monkeypatch.setattr(main, "create_app", lambda **kwargs: kwargs)
    app = main.create_default_app()
    assert app["backup"] is None and app["llm"] == ("gemini", {})


def test_default_app_configures_backup_without_reading_dotenv(monkeypatch):
    from src.api import main

    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "a1" * 16)
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "fake")
    monkeypatch.setattr(main, "dotenv_values", lambda path: {})
    monkeypatch.setattr(main, "GeminiLLM", lambda **kwargs: ("gemini", kwargs))
    monkeypatch.setattr(main, "CloudflareLLM", lambda: "backup")
    monkeypatch.setattr(main, "create_app", lambda **kwargs: kwargs)
    app = main.create_default_app()
    assert app["backup"] == "backup" and app["llm"] == ("gemini", {"attempts": 1})
