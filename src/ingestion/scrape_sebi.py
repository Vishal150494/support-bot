"""Downloads SEBI investor-education FAQ PDFs from the SEBI FAQ directory page.

Output:
  data/raw/sebi/pdfs/          — downloaded PDFs
  data/raw/sebi/pdf_manifest.jsonl — {filename, source_url, source_category, title} per PDF

Run parse_sebi_pdfs.py next to extract text.
"""

import re
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from src.ingestion.scraping import fetch_time, robots_for, save_records, saved_records

FAQ_DIRECTORY_URL = "https://www.sebi.gov.in/sebiweb/other/OtherAction.do?doFaq=yes"
BASE_URL = "https://www.sebi.gov.in"
PDF_DIR = Path(__file__).parents[2] / "data" / "raw" / "sebi" / "pdfs"
MANIFEST_PATH = PDF_DIR.parent / "pdf_manifest.jsonl"
REQUEST_DELAY = 1.5

# Keywords to match against link text (lower-cased) -> our taxonomy (section 3 shortlist)
WANTED: list[tuple[str, str]] = [
    ("mutual fund", "mutual-fund-basics"),
    ("glossary", "investor-education"),
    ("investor grievance", "complaints"),
    ("scores", "complaints"),
    ("general", "investor-education"),
    ("kyc", "regulations"),
    ("investor education", "investor-education"),
    ("derivative", "regulations"),
    ("secondary market", "regulations"),
    ("buyback", "regulations"),
    ("buy back", "regulations"),
    ("portfolio manager", "regulations"),
    ("settlement", "regulations"),
]
EXCLUDED = (
    "fund intermediar",
    "fund distributor",
    "exchange member",
    "settlement applicant",
    "applicants for settlement",
    "settlement proceedings",
    "members of commodity derivatives exchanges",
    "settlement regulations 2026",
    "settlement scheme 2020",
    "settlement helpdesk facility",
)


def excluded_title(title: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]+", " ", title.casefold())
    return any(keyword in normalized for keyword in EXCLUDED)


def _match_category(link_text: str) -> str | None:
    lower = link_text.lower()
    if excluded_title(link_text):
        return None
    for keyword, category in WANTED:
        if keyword in lower:
            return category
    return None


def discover_pdfs() -> list[tuple[str, str, str, str]]:
    """Return URL, filename, category and link title for each investor FAQ."""
    resp = requests.get(FAQ_DIRECTORY_URL, timeout=15)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    seen: set[str] = set()
    results: list[tuple[str, str, str, str]] = []
    for a in soup.find_all("a", href=True):
        href: str = a["href"]
        if not href.lower().endswith(".pdf"):
            continue
        title = a.get_text(" ", strip=True)
        category = _match_category(title)
        if category is None:
            continue
        full_url = urljoin(BASE_URL, href)
        if full_url in seen:
            continue
        seen.add(full_url)
        filename = href.rstrip("/").split("/")[-1]
        results.append((full_url, filename, category, title))

    return results


def download_pdf(url: str, dest: Path) -> bool:
    resp = requests.get(url, timeout=30)
    if resp.status_code in (404, 410):
        return False
    resp.raise_for_status()
    if not resp.content.startswith(b"%PDF-"):
        print(f"  SKIP {url}: expected a PDF")
        return False
    pending = dest.with_suffix(".tmp")
    pending.write_bytes(resp.content)
    pending.replace(dest)
    return True


def run() -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    robots = robots_for(BASE_URL, REQUEST_DELAY)
    agent = requests.utils.default_user_agent()
    if not robots.can_fetch(agent, FAQ_DIRECTORY_URL):
        raise PermissionError("SEBI robots.txt disallows its FAQ directory")
    pdfs = discover_pdfs()
    print(f"Found {len(pdfs)} relevant PDFs on SEBI FAQ directory")

    manifest = saved_records(MANIFEST_PATH)
    for i, (url, filename, category, title) in enumerate(pdfs):
        dest = PDF_DIR / filename
        if not robots.can_fetch(agent, url) or (manifest.get(url, {}).get("fetched_at") and dest.exists()):
            continue
        print(f"[{i+1}/{len(pdfs)}] {filename} ({category})")
        time.sleep(REQUEST_DELAY)
        if download_pdf(url, dest):
            manifest[url] = {
                "filename": filename, "source_url": url, "source_category": category,
                "title": title, "fetched_at": fetch_time(),
            }
            save_records(MANIFEST_PATH, manifest)

    current = {url: manifest[url] for url, *_ in pdfs if url in manifest}
    if pdfs:
        save_records(MANIFEST_PATH, current)
    print(f"{len(current)} current PDFs in {MANIFEST_PATH}")


if __name__ == "__main__":
    run()
