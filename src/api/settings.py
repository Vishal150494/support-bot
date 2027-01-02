from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_path: Path = Path(__file__).resolve().parents[2] / "data" / "app.sqlite3"
    requests_per_minute: int = 10
    requests_per_day: int = 450
    strong_requests_per_day: int = 18
    questions_per_visitor_per_day: int = 15
    questions_per_address_per_day: int = 100
    documents_per_visitor_per_day: int = 5
    max_wait_seconds: float = 60
    pause_seconds: float = 120
    trusted_proxies: tuple[str, ...] = ()
    documents_per_address_per_day: int = 30
