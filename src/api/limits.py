"""Shared request counters and model rate limiting."""

import hmac
import secrets
import sqlite3
import threading
import time
from contextlib import closing, contextmanager

from src.api.settings import Settings
from src.generation.llm import STRONG_MODEL, QuotaExceeded

_DAY = 86_400


class PersonalLimit(Exception):
    def __init__(self, action):
        super().__init__(action)
        self.action = action


class ServiceBusy(Exception):
    pass


class _PersonalCount:
    def __init__(self, day, counters):
        self.day = day
        self.counters = counters
        self.returned = False
        self.lock = threading.Lock()


class Limits:
    def __init__(self, settings: Settings):
        self.settings = settings
        settings.database_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(settings.database_path)) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS address_key (id INTEGER PRIMARY KEY, secret BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS caps (
                    bucket TEXT, subject TEXT, day INTEGER, count INTEGER NOT NULL,
                    PRIMARY KEY (bucket, subject, day)
                );
                CREATE TABLE IF NOT EXISTS model_calls (at REAL NOT NULL, model TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS model_call_time ON model_calls(at);
            """)
            db.execute("INSERT OR IGNORE INTO address_key VALUES (1, ?)", (secrets.token_bytes(32),))
            self.address_key = db.execute("SELECT secret FROM address_key WHERE id=1").fetchone()[0]

    @contextmanager
    def _transaction(self):
        with closing(sqlite3.connect(self.settings.database_path, timeout=10)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def _personal(self, limits):
        day = int(time.time()) // _DAY
        with self._transaction() as db:
            db.execute("DELETE FROM caps WHERE day < ?", (day - 1,))
            for bucket, subject, limit in limits:
                counter = db.execute(
                    "SELECT count FROM caps WHERE bucket=? AND subject=? AND day=?", (bucket, subject, day)
                ).fetchone()
                if (counter[0] if counter else 0) >= limit:
                    raise PersonalLimit("files" if bucket.endswith("documents") else "questions")
                db.execute(
                    "INSERT INTO caps VALUES (?, ?, ?, 1) "
                    "ON CONFLICT(bucket, subject, day) DO UPDATE SET count=count+1",
                    (bucket, subject, day),
                )
        return _PersonalCount(day, [(bucket, subject) for bucket, subject, _ in limits])

    def _address_digest(self, address: str) -> str:
        return hmac.digest(self.address_key, address.encode("utf-8"), "sha256").hex()

    def question(self, visitor: str, address: str):
        return self._personal((
            ("visitor_questions", visitor, self.settings.questions_per_visitor_per_day),
            ("address_questions", self._address_digest(address), self.settings.questions_per_address_per_day),
        ))

    def document(self, visitor: str, address: str):
        return self._personal((
            ("visitor_documents", visitor, self.settings.documents_per_visitor_per_day),
            ("address_documents", self._address_digest(address), self.settings.documents_per_address_per_day),
        ))

    def return_personal(self, count: _PersonalCount) -> None:
        with count.lock:
            if count.returned:
                return
            with self._transaction() as db:
                for bucket, subject in count.counters:
                    db.execute(
                        "UPDATE caps SET count=MAX(count - 1, 0) "
                        "WHERE bucket=? AND subject=? AND day=?",
                        (bucket, subject, count.day),
                    )
            count.returned = True

    def model(self, model: str) -> None:
        deadline = time.monotonic() + self.settings.max_wait_seconds
        while True:
            with self._transaction() as db:
                now = time.time()
                day_start = int(now) // _DAY * _DAY
                db.execute("DELETE FROM model_calls WHERE at < ?", (now - 2 * _DAY,))
                total, strong = db.execute(
                    "SELECT count(*), count(CASE WHEN model=? THEN 1 END) FROM model_calls WHERE at >= ?",
                    (STRONG_MODEL, day_start),
                ).fetchone()
                if total >= self.settings.requests_per_day:
                    raise ServiceBusy
                if model == STRONG_MODEL and strong >= self.settings.strong_requests_per_day:
                    raise QuotaExceeded("Strong model daily limit reached")
                count, first = db.execute(
                    "SELECT count(*), min(at) FROM model_calls WHERE at > ?", (now - 60,)
                ).fetchone()
                if count < self.settings.requests_per_minute:
                    db.execute("INSERT INTO model_calls VALUES (?, ?)", (now, model))
                    return
                wait = first + 60 - now if first is not None else 60
            if time.monotonic() + wait > deadline:
                raise ServiceBusy
            time.sleep(wait)
