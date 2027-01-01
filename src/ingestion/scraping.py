import json
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.robotparser import RobotFileParser

import requests


def robots_for(base_url: str, delay: float) -> RobotFileParser:
    url = f"{base_url}/robots.txt"
    response = requests.get(url, timeout=15)
    robots = RobotFileParser(url)
    if response.status_code not in (404, 410):
        response.raise_for_status()
        robots.parse(response.text.splitlines())
    else:
        robots.parse(["User-agent: *", "Disallow:"])
    time.sleep(delay)
    return robots


def fetch_time() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def saved_records(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as stream:
        return {record["source_url"]: record for record in map(json.loads, stream)}


def save_records(path: Path, records: dict[str, dict]) -> None:
    pending = path.with_suffix(".tmp")
    with pending.open("w", encoding="utf-8") as stream:
        for record in records.values():
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    pending.replace(path)


def scrape_articles(
    articles: list[tuple[str, str, str]], path: Path, scrape, robots: RobotFileParser, delay: float
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    records = saved_records(path)
    user_agent = requests.utils.default_user_agent()
    for url, first, second in articles:
        if records.get(url, {}).get("fetched_at") or not robots.can_fetch(user_agent, url):
            continue
        time.sleep(delay)
        record = scrape(url, first, second)
        if record:
            records[url] = record
            save_records(path, records)
    print(f"{len(records)} saved records in {path}")
