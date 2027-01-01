# Evaluation report

## Verified locally

The supported Python range is 3.11–3.13. The Stage 8 run on Windows passed Ruff and reported 97 passing tests and one AnyIO pytest deprecation warning. The browser smoke test used fake retrieval and model responses. It displayed a referenced answer and downloaded a PDF whose answer text and source URL were checked.

In a fresh local checkout, `poetry install --without ml` succeeded, Ruff passed, and pytest reported 97 passing tests with the same warning. An offline check used the preserved raw backup to exercise PDF parsing, cleaning, and chunking without a second live scrape. After fixing a Windows console encoding error in the cleaning summary, the isolated checkout produced 1,957 chunks from the backup.

## Live evaluation pending

| Check | Result |
| --- | --- |
| Corpus and eval source coverage | All 42 expected source keys occur in raw records and final chunks |
| Vector and hybrid hit rates at 1, 3, and 5 | Awaiting the rebuilt Chroma index |
| Answer and refusal evaluation | Awaiting the rebuilt index and access to Gemini |
| SIP export inspection and browser chat with Gemini | Awaiting the same prerequisites |

Retrieval hit rate measures whether an expected source appears in the result set. The answer check counts answers citing an expected source, and the refusal check compares returned reasons with the expected labels. Neither check establishes the factual accuracy of every sentence.

## Final corpus

Counts verified on 2027-01-01 after live fetching and offline cleaning and chunking.

| Source | Documents | Chunks |
| --- | ---: | ---: |
| Zerodha | 1,466 | 2,820 |
| AMFI | 23 | 159 |
| SEBI | 18 | 802 |
| Total | 1,507 | 3,781 |

Seven retained Zerodha documents have unknown fetch timestamps. The final chunks SHA-256 is `f74c9a00eeda4464c75ff1932a27fab2a1960126aade4e29b7c3d2c2f0357c90`.

The official consolidated SEBI regulations cover Base Expense Ratio. AMFI's expense-ratio page still describes the previous regulatory framework. [SEBI consolidated regulations](https://www.sebi.gov.in/legal/regulations/oct-2026/securities-and-exchange-board-of-india-mutual-funds-regulations-2026-last-amended-on-october-10-2026-_105356.html) · [AMFI expense-ratio page](https://www.amfiindia.com/investor/knowledge-center-info?zoneName=expenseRatio)
