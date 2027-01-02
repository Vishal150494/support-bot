"""Scrapes AMFI Investor Corner topic pages and saves as JSONL.

Output: data/raw/amfi/articles.jsonl

amfiindia.com/investor is a Next.js SPA — URLs extracted from RSC payload 2026-06-30.
Two base paths (verified live):
  Knowledge Centre  → /investor/knowledge-center-info?zoneName=
  Investor Centre   → /investor/become-mf-distributor?zoneName=
"""

from pathlib import Path

import requests
from bs4 import BeautifulSoup

from src.ingestion.scraping import fetch_time, robots_for, scrape_articles

BASE_URL = "https://www.amfiindia.com"
_KC = f"{BASE_URL}/investor/knowledge-center-info?zoneName="   # Knowledge Centre
_IC = f"{BASE_URL}/investor/become-mf-distributor?zoneName="  # Investor Centre
REQUEST_DELAY = 1.5
OUTPUT_DIR = Path(__file__).parents[2] / "data" / "raw" / "amfi"

# ponytail: hardcoded — re-probe RSC payload if AMFI restructures
# (url, label, category)
TOPICS: list[tuple[str, str, str]] = [
    # --- Knowledge Centre ---
    (_KC + "HistoryOfMutualFundsInIndia",           "HistoryOfMutualFundsInIndia",          "mutual-fund-basics"),
    (_KC + "IntroductionMutualFunds",               "IntroductionMutualFunds",              "mutual-fund-basics"),
    (_KC + "TypesOfMutualFundSchemes",              "TypesOfMutualFundSchemes",             "mutual-fund-basics"),
    (_KC + "expenseRatio",                          "expenseRatio",                         "mutual-fund-basics"),
    (_KC + "riskInMutualFunds",                     "riskInMutualFunds",                    "mutual-fund-basics"),
    (_KC + "AdvantagesOfInvestingInMutualFunds",    "AdvantagesOfInvestingInMutualFunds",   "mutual-fund-basics"),
    (_KC + "CategorizationOfMutualFundSchemes",     "CategorizationOfMutualFundSchemes",    "mutual-fund-basics"),
    (_KC + "NetAssetValueNAV",                      "NetAssetValueNAV",                     "mutual-fund-basics"),
    (_KC + "MythsAndFactsAboutMutualFunds",         "MythsAndFactsAboutMutualFunds",        "mutual-fund-basics"),
    (_KC + "DirectPlan",                            "DirectPlan",                           "mutual-fund-basics"),
    (_KC + "CutOffTimingsAndNewRuleOnApplicableNAV","CutOffTimingsAndNewRuleOnApplicableNAV","mutual-fund-basics"),
    # --- Investor Centre ---
    (_IC + "HowtoInvestInMF",                      "HowtoInvestInMF",                      "mutual-fund-basics"),
    (_IC + "KnowYourCustomer",                      "KnowYourCustomer",                     "investor-protection"),
    (_IC + "HowTowithdrawMoneyInMF",                "HowTowithdrawMoneyInMF",               "mutual-fund-basics"),
    (_IC + "sip",                                   "sip",                                  "mutual-fund-basics"),
    (_IC + "MinorAttainingMajority",                "MinorAttainingMajority",               "investor-protection"),
    (_IC + "deathOfUnitHolder",                     "deathOfUnitHolder",                    "grievance-redressal"),
    (_IC + "nomination",                            "nomination",                           "investor-protection"),
    (_IC + "trackYourMF",                           "trackYourMF",                          "mutual-fund-basics"),
    (_IC + "downloadVariousForms",                  "downloadVariousForms",                 "investor-protection"),
    (_IC + "InvestorService",                       "InvestorService",                      "grievance-redressal"),
    (_IC + "changeBankDetails",                     "changeBankDetails",                    "investor-protection"),
    (_IC + "consolidatedAcct",                      "consolidatedAcct",                     "mutual-fund-basics"),
]


def get_topic_urls() -> list[tuple[str, str, str]]:
    """Return (url, label, category) for every live AMFI topic."""
    return TOPICS


def scrape_topic(url: str, label: str, category: str) -> dict | None:
    """Fetch one topic page and return a raw record, or None on failure."""
    resp = requests.get(url, timeout=15)
    if resp.status_code in (404, 410):
        return None
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    # Pages use Material UI (SSR). The h2 is the section heading; its grandparent
    # div contains all Q&A content. The div.maxWidth sibling only holds a toolbar.
    title_el = soup.find("h2") or soup.find("h1")
    content_el = None
    if title_el and title_el.parent and title_el.parent.parent:
        content_el = title_el.parent.parent

    title = title_el.get_text(strip=True) if title_el else label
    text = content_el.get_text(separator="\n", strip=True) if content_el else ""

    if not text:
        print(f"  SKIP {url}: no content extracted")
        return None

    return {
        "source_domain": "amfi",
        "source_category": category,
        "source_url": url,
        "fetched_at": fetch_time(),
        "title": title,
        "text": text,
    }


def run(limit: int | None = None) -> None:
    robots = robots_for(BASE_URL, REQUEST_DELAY)
    topics = get_topic_urls()
    if limit:
        topics = topics[:limit]
    print(f"Scraping {len(topics)} AMFI topic URLs")

    scrape_articles(topics, OUTPUT_DIR / "articles.jsonl", scrape_topic, robots, REQUEST_DELAY)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Scrape AMFI Investor Corner")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    run(limit=None if args.all else args.limit)
