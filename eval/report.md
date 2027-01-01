# Evaluation report

## Verified locally

The supported Python range is 3.11–3.13. The Stage 8 run on Windows passed Ruff and reported 97 passing tests and one AnyIO pytest deprecation warning. The browser smoke test used fake retrieval and model responses. It displayed a referenced answer and downloaded a PDF whose answer text and source URL were checked.

## Live evaluation pending

| Check | Result |
| --- | --- |
| Corpus and eval source coverage | Live preparation running |
| Vector and hybrid hit rates at 1, 3, and 5 | Awaiting the rebuilt Chroma index |
| Answer and refusal evaluation | Awaiting the rebuilt index and access to Gemini |
| SIP export inspection and browser chat with Gemini | Awaiting the same prerequisites |

Retrieval hit rate measures whether an expected source appears in the result set. The answer check counts answers citing an expected source, and the refusal check compares returned reasons with the expected labels. Neither check establishes the factual accuracy of every sentence.

The official consolidated SEBI regulations cover Base Expense Ratio. AMFI's expense-ratio page still describes the previous regulatory framework. [SEBI consolidated regulations](https://www.sebi.gov.in/legal/regulations/oct-2026/securities-and-exchange-board-of-india-mutual-funds-regulations-2026-last-amended-on-october-10-2026-_105356.html) · [AMFI expense-ratio page](https://www.amfiindia.com/investor/knowledge-center-info?zoneName=expenseRatio)
