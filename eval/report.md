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

Counts verified on 2027-01-01 after the reviewer-requested offline rebuild. Each retained chunk is attributed to its first source.

| Source | Documents | Chunks |
| --- | ---: | ---: |
| Zerodha | 1,459 | 2,354 |
| AMFI | 23 | 153 |
| SEBI | 14 | 650 |
| Total | 1,496 | 3,157 |

The rebuild excluded seven undated Zerodha records and four SEBI documents intended for other audiences. It collapsed 246 identical copies, retaining alternate URLs on 207 chunks. All 42 eval source keys are represented. The output has zero identical copies, zero question-only chunks, and nine chunks under 100 characters. Eight have no neighbour in their document. The remaining piece has 39 characters and its neighbour has 1,998, so the combination exceeds the 2,000-character content budget.

The revised chunks SHA-256 is `e43bd1cdffa297f608a9d61036fef7623f2cd339d38ff3d41b947f02067719e7`. The notebook embeds the title, a newline, and the chunk text. Chroma stores the chunk text alone as the document.

## Zerodha references

Reviewed 20 examples from the saved articles. The comma case in the Kite Connect FAQ was a field in an error message. It keeps its line break without becoming a heading. The examples below show the excerpts before and after joining, with ↵ representing the original line break.

| Article | Before | After |
| --- | --- | --- |
| `buyback` | See ↵ How to apply for Buyback through the open market? | See How to apply for Buyback through the open market? |
| `impact-of-bonus-issue-on-equity-futures-options` | see ↵ How to clear the Kite app data? | see How to clear the Kite app data? |
| `how-do-i-withdraw-money-from-my-trading-account` | visit ↵ How much time does it take to process a withdrawal request? | visit How much time does it take to process a withdrawal request? |
| `how-to-transfer-shares-from-my-zerodha-demat-account-to-another-demat-account` | see, ↵ How to transfer shares from the Zerodha account using CDSL Easiest? | see, How to transfer shares from the Zerodha account using CDSL Easiest? |
| `kite-app-order-window` | and ↵ What does Day, Immediate and Minutes Validity mean? | and What does Day, Immediate and Minutes Validity mean? |

The official consolidated SEBI regulations cover Base Expense Ratio. AMFI's expense-ratio page still describes the previous regulatory framework. [SEBI consolidated regulations](https://www.sebi.gov.in/legal/regulations/oct-2026/securities-and-exchange-board-of-india-mutual-funds-regulations-2026-last-amended-on-october-10-2026-_105356.html) · [AMFI expense-ratio page](https://www.amfiindia.com/investor/knowledge-center-info?zoneName=expenseRatio)
