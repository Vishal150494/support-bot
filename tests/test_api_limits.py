import pytest

from src.generation.llm import QuotaExceeded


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
