"""Scrapes Zerodha Support Center articles via sitemap and saves as JSONL.

Output: data/raw/zerodha/articles.jsonl
Each line: {source_domain, source_category, source_url, title, text, fetched_at}
"""

import re
from pathlib import Path
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup

from src.ingestion.scraping import fetch_time, robots_for, scrape_articles

BASE_URL = "https://support.zerodha.com"
SITEMAP_URL = f"{BASE_URL}/sitemap.xml"
EXCLUDE_PATH = "/contact-us"
REQUEST_DELAY = 1.5  # seconds — be a polite crawler
OUTPUT_DIR = Path(__file__).parents[2] / "data" / "raw" / "zerodha"

# Capture top-level category (group 1) and immediate subcategory (group 2).
# URLs: /category/{top}/{subcat}/[{subsub}/]articles/{slug}
ARTICLE_PATTERN = re.compile(
    r"https://support\.zerodha\.com/category/([^/]+)/([^/]+)/(?:[^/]+/)*articles/([^?#]+)"
)

# Subcategory checked first (more specific); top-level is the fallback.
# Both live in the same dict — no overlap between top-level and subcat slugs.
CATEGORY_MAP: dict[str, str] = {
    # top-level fallbacks
    "account-opening": "account-opening",
    "your-zerodha-account": "account-management",
    "trading-and-markets": "orders-execution",
    "funds": "funds-settlement",
    "mutual-funds": "coin-mutual-funds",
    "console": "general",
    # subcategory overrides (verified from sitemap 2026-06-30)
    "corporate-actions": "corporate-actions",
    "margins": "margins-leverage",
    "coin-general": "coin-mutual-funds",
    "features-on-coin": "coin-mutual-funds",
    "payments-and-orders": "coin-mutual-funds",
    "understanding-mutual-funds": "coin-mutual-funds",
    "adding-bank-accounts": "funds-settlement",
    "adding-funds": "funds-settlement",
    "fund-withdrawal": "funds-settlement",
    "transfer-of-shares-and-conversion-of-shares": "account-management",
    "account-modification-and-segment-addition": "account-management",
}


def fetch_article_urls(limit: int | None = None) -> list[tuple[str, str, str]]:
    """Return (url, top_cat, subcat) tuples sampled evenly across top-level categories."""
    resp = requests.get(SITEMAP_URL, timeout=15)
    resp.raise_for_status()

    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ElementTree.fromstring(resp.content)

    from collections import defaultdict
    by_cat: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for loc in root.findall(".//sm:loc", ns):
        url = (loc.text or "").strip()
        if EXCLUDE_PATH in url:
            continue
        m = ARTICLE_PATTERN.match(url)
        if m:
            by_cat[m.group(1)].append((url, m.group(1), m.group(2)))

    if not limit or not by_cat:
        return [item for items in by_cat.values() for item in items]

    per_cat = max(1, limit // len(by_cat))
    results: list[tuple[str, str, str]] = []
    for items in by_cat.values():
        results.extend(items[:per_cat])
    return results[:limit]


def scrape_article(url: str, top_cat: str, subcat: str) -> dict | None:
    """Fetch one article page and return a raw record, or None on failure."""
    resp = requests.get(url, timeout=15)
    if resp.status_code in (404, 410):
        return None
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    # Zerodha support center uses Tailwind — h1 is always present; body is the
    # first classless <div> sibling immediately after the <h1>.
    title_el = soup.find("h1")
    body_el = None
    if title_el:
        # First sibling div with no class = article body (not nav/related/CTA sections)
        for sib in title_el.find_next_siblings("div"):
            if not sib.get("class"):
                body_el = sib
                break

    if not title_el or not body_el:
        print(f"  SKIP {url}: couldn't locate title/body elements")
        return None

    category = CATEGORY_MAP.get(subcat) or CATEGORY_MAP.get(top_cat, "general")
    return {
        "source_domain": "zerodha",
        "source_category": category,
        "source_url": url,
        "fetched_at": fetch_time(),
        "title": title_el.get_text(strip=True),
        "text": body_el.get_text(separator="\n", strip=True),
    }


def run(limit: int | None = 10) -> None:
    robots = robots_for(BASE_URL, REQUEST_DELAY)
    if not robots.can_fetch(requests.utils.default_user_agent(), SITEMAP_URL):
        raise PermissionError("Zerodha robots.txt disallows its sitemap")
    urls = fetch_article_urls(limit=limit)
    print(f"Found {len(urls)} Zerodha article URLs")
    scrape_articles(urls, OUTPUT_DIR / "articles.jsonl", scrape_article, robots, REQUEST_DELAY)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Scrape Zerodha Support Center")
    parser.add_argument("--limit", type=int, default=10, help="Articles to scrape (default 10 for smoke test)")
    parser.add_argument("--all", action="store_true", help="Scrape all articles (overrides --limit)")
    args = parser.parse_args()
    run(limit=None if args.all else args.limit)
