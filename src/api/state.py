"""Keep short-lived chat content in memory and invalidate cached answers on index changes."""

import hashlib
import secrets
import time
from concurrent.futures import Future
from threading import Lock

from src import config
from src.generation.answer import Answer

_DAY = 86_400


def _index_version() -> tuple:
    versions = []
    for filename in ("chroma.sqlite3", "chroma.sqlite3-wal"):
        try:
            stat = (config.DB_DIR / filename).stat()
        except FileNotFoundError:
            versions.append(None)
        else:
            versions.append((stat.st_ino, stat.st_mtime_ns, stat.st_size))
    return tuple(versions)


class ChatState:
    def __init__(self):
        self.lock = Lock()
        self.records = {}
        self.cache: dict[bytes, Future[Answer]] = {}
        self.index_version = None

    def expire(self) -> None:
        now = time.monotonic()
        with self.lock:
            for identifier in [key for key, value in self.records.items() if value[0] <= now]:
                del self.records[identifier]

    def put(self, kind: str, visitor: str, content) -> str:
        identifier = secrets.token_hex(24)
        with self.lock:
            self.records[identifier] = (time.monotonic() + _DAY, kind, visitor, content)
        return identifier

    def get(self, identifier: str, kind: str, visitor: str):
        with self.lock:
            record = self.records.get(identifier)
            if record and record[0] > time.monotonic() and record[1:3] == (kind, visitor):
                return record[3]
        return None

    def answer(self, question: str, compute) -> Answer:
        key = hashlib.sha256(" ".join(question.casefold().split()).encode("utf-8")).digest()
        version = _index_version()
        with self.lock:
            if version != self.index_version:
                self.cache.clear()
                self.index_version = version
            previous = self.cache.get(key)
            if previous is None:
                self.cache[key] = pending = Future()
        if previous is not None:
            return previous.result()
        try:
            result = compute()
        except BaseException as error:
            pending.set_exception(error)
            with self.lock:
                if self.cache.get(key) is pending:
                    self.cache.pop(key)
            raise
        if result.file_request:
            with self.lock:
                if self.cache.get(key) is pending:
                    self.cache.pop(key)
        pending.set_result(result)
        return result
