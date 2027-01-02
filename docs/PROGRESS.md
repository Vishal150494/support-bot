# Progress

**Status:** stage 9 code and local checks complete, live Gemini verification assigned to Vishal
**Stage and branch:** 9, `report`
**Next task:** Vishal's live retest

## Needs Vishal
- Run `poetry run python -m eval.run_answers --output data/eval/answers-after-live-fixes.json` from the project root for a fresh live score. Use the first ten answerable results for Stage 5. Review the refusal reasons and any refused answerable questions for Stage 6.
- Restart with `poetry run uvicorn src.api.main:create_default_app --factory --no-proxy-headers --no-access-log` and open `http://127.0.0.1:8000`. Ask “What is a SIP for beginners?” and follow up with “I would like to have this response in a professional PDF”. Check the source list in chat and in the file. Request CSV and Excel for exercised and shorted options and check what each percentage applies to. Try the composer on a touch screen and with an input method.
- Compare the model-rate defaults in `src/api/settings.py` with the limits shown for your Gemini project in Google AI Studio.
- Claude is handling the hosting comparison.

## Plan issues
The revised chunks cover all 42 distinct keys in `eval/questions.json`, including keys represented by alternate URLs.

The page acceptance test rejects the capitalized word `Markdown` anywhere in the HTML and scripts, including an introductory sentence. The page uses lowercase `markdown` in the introduction and download label.

## Results
- The five follow-up fixes passed Ruff, the JavaScript syntax and behavior checks, and all 257 tests. Pytest reported one AnyIO deprecation warning.
- The files and chat changes passed Ruff, the JavaScript syntax check, and all 241 tests. Pytest reported one AnyIO deprecation warning.
- In Edge with a fake model, checked whole segments and lists, distinct source labels, keyboard sending and multiline growth, waiting and Stop, clipboard text with addresses, draft recovery, refresh, New chat, expired-answer retry, and a PDF download link.
- Rescored the saved round-two answers with alternate URLs. 29/30 answers and 10/10 refusals pass. `q26` remains the only automatic miss because its valid sources are not in the expected list. The answers were measured before the readability changes.
- Local live-fix verification passed Ruff, the JavaScript syntax check, and all 213 tests. Pytest reported one AnyIO deprecation warning.
- PR #14 review fixes passed Ruff and all 205 local tests. Pytest reported one AnyIO deprecation warning.
- Round 2 local retrieval. Vector hit rates at 1, 3, and 5 were 24/30, 26/30, and 28/30. Hybrid scored 24/30, 28/30, and 29/30 and became the shared default. Vector missed `q01` and `q23`. Hybrid missed `q27`.
- Before round 2, Vishal's `poetry run python -m eval.run_answers` results were verified from the 40 saved responses. 26 of 30 answers cited an expected source. All 10 refusals had the expected reason.
- Reviewer reading and the top ten vector hits for `q01`, `q23`, and `q29` are in `eval/report.md`. Their expected results first appear at ranks 21, 6, and 1 respectively, counting alternate URLs.
- 2027-01-01. Verified the Colab files and loaded 3,157 chunks. Vector hit rates at 1, 3, and 5 were 24/30, 26/30, and 28/30. Hybrid scored 22/30, 27/30, and 28/30. Both missed `q01` and `q23` at rank 5. Vector remains the default because it won at rank 1 and tied at rank 5. The 0.8 gate passed.
- 2027-01-01. Browser smoke test with fake retrieval and a fake model passed. Submitted a SIP question, saw its source link, generated a PDF from the answer, and verified the downloaded file's text and source.
- 2027-01-01. The live `prepare` process fetched and parsed the sources, then stopped on a Windows console encoding error while printing the cleaning summary. After correcting the output and preserving distinct source URLs, `poetry run python -m src.ingestion.clean` and `poetry run python -m src.ingestion.chunk` completed from those saved records without repeating the network requests.
- 2027-01-01. Rebuilt from the saved raw corpus with no network requests. Zerodha has 1,459 cleaned documents and 2,354 primary-source chunks. AMFI has 23 and 153. SEBI has 14 and 650. The total is 1,496 documents and 3,157 chunks.
- 2027-01-01. Collapsed 246 identical copies. The output has zero identical copies, zero question-only chunks, and nine chunks under 100 characters. Eight come from documents with only one chunk. The ninth cannot fit with its only neighbour within the 2,000-character content budget. `poetry run python -m eval.run_retrieval --check-sources` covered all 42 source keys.
- 2027-01-01. Revised `data/processed/chunks.jsonl` is 4,233,635 bytes with SHA-256 `e43bd1cdffa297f608a9d61036fef7623f2cd339d38ff3d41b947f02067719e7`. This supersedes the earlier Colab handoff.
- 2027-01-01. SEBI's [consolidated Mutual Funds Regulations, 2026](https://www.sebi.gov.in/legal/regulations/oct-2026/securities-and-exchange-board-of-india-mutual-funds-regulations-2026-last-amended-on-october-10-2026-_105356.html) cover Base Expense Ratio in regulation 66. The [AMFI Knowledge Centre expense-ratio page](https://www.amfiindia.com/investor/knowledge-center-info?zoneName=expenseRatio) still describes Total Expense Ratio under regulation 52 and cites April 2020 limits.

## Done
- Fixed document fallback and refusal retries, preserved repeated-label text, and removed complete retrieved-ID brackets. Ruff passed; pytest reported 310 passed with one AnyIO deprecation warning.
- Reordered the empty example settings so the guard does not misread the next setting name as a filled token.
- Added the Cloudflare privacy note, fake-tested `eval.run_answers --backup`, documented backup settings and trial results, and fixed the page check. Ruff passed and pytest reported 304 passed with one AnyIO warning.
- Added shared answer and document text cleaning, repeated-label cleanup, and the accepted-answer retry for `out_of_scope`. Focused acceptance passed (15), the new cleaner tests passed (2), Ruff passed, and full pytest reported 302 passed and 1 unrelated Stage 8 page-content failure.
- Added idempotent same-day counter refunds for unavailable or busy model requests and specific 429 reset messages. Focused acceptance passed (5), the new counter test and limits suite passed (3), Ruff passed, and full pytest reported 292 passed and 9 failures in unrelated acceptance coverage.
- Added thread-safe model routing with per-model pauses, backup fallback, app credential wiring and pause settings. Focused backup/pause tests passed (12); Ruff passed; full pytest reported 287 passed and 13 failures in existing answer-cleaning and later-stage checks.
- Added the Cloudflare structured-output client and `ModelUnavailable`. Backup acceptance passed (11); Ruff passed; full pytest reported 273 passed and 24 failures in existing answer-cleaning and later-stage acceptance coverage.
- Recognized “including” and “includes” in source requests and kept explicit exclusions in force.
- Restored the last question to the composer when a refresh interrupted its reply.
- Moved Copy to the end of each answer, below its sources.
- Checked only percentage numbers present in CSV and Excel, and accepted the first meaningful basis word.
- Used the primary pointer for Enter behavior and hid the keyboard hint on touch-first devices.
- Saved up to 50 chat entries for the tab and made expired follow-ups recoverable without clearing the conversation.
- Added Stop, Copy and New chat, with late responses ignored after cancellation.
- Kept the growing composer visible, added keyboard sending, and restored questions after failed requests when the draft was empty.
- Kept plain labels for filler items and added one small-model correction when a spreadsheet loses a percentage basis.
- Kept file sources in one final list or worksheet, with a deduplicated source column only when requested for CSV.
- Added report-only scoring with alternate URLs and verified that the saved answers checkpoint stayed byte-for-byte unchanged.
- Grouped whole answer segments into paragraphs and lists, with sources listed once at the end in the browser and terminal.
- Loaded the embedding model from cache first and warmed it in the background for the real app. Failed warmups leave the first search free to retry.
- Fixed Gemini transport retries, gave document attempts a longer timeout and single-shot fallback, and added sanitized diagnostics.
- PR #14 review fix 5. Logged unexpected exception types and code locations while keeping the existing response and excluding request and provider details.
- PR #14 review fix 4. Serialized lazy embedding model initialization so simultaneous first requests share one load.
- PR #14 review fix 3. Limited documents to 30 per address per day by default and made address and visitor document counters transactional.
- PR #14 review fix 2. Required a reference to the previous answer for ambiguous file requests and recognized common conversational introductions.
- PR #14 review fix 1. Preserved document facts and limited repeat checks to whole titles and headings.
- Finished the round 2 report and README. In a fresh source folder, Poetry installed successfully and offline preparation produced 3,157 chunks from the saved scrape. Ruff passed, and pytest reported 185 passed with one dependency warning.
- Rendered and reviewed the three PDF pages, three Word pages, and twelve PowerPoint slides in the round 2 samples. Verified a typed question-to-PDF flow in a browser with fakes.
- Removed the answer buttons and the document creation route. The introduction lists the six formats people can request in chat.
- Recognized natural file requests and added the model's uncached second check for follow-up requests.
- Added PowerPoint and guide-driven document writing. Adapted the approved export designs and widened Word table columns for long cells.
- Expanded answer context to eight chunks, added SEBI publication dates, and replaced obsolete addresses in prompt text.
- Indexed article and alternate URL words, widened hybrid candidates, and centralized the search default.
- Applied the corpus review fixes, verified 20 real Zerodha link examples, and recorded five before-and-after examples in `eval/report.md`. Verified title-prefixed embeddings with a fake model and alternate URLs with a temporary Chroma index. Ruff passed. Pytest reported 126 passed and one dependency warning.
- Audited the corpus against all 42 eval source keys, fixed cleaning that dropped distinct source URLs, and froze the final chunks for Colab. Ruff passed. Pytest reported 98 passed and one dependency warning.
- Drafted the setup guide and the evaluation report with verified local results and outstanding live checks.
- Finished the browser chat and download flow. Ruff and the JavaScript syntax check passed. Pytest reported 97 passed and one dependency warning.
- Wired concurrent API requests, visitor-owned answers and documents, a normalized answer cache, and safe downloads. Twenty focused API acceptance tests passed before adding the static page.
- Added SQLite-backed model and visitor limits, including the strong-model allowance and keyed address hashes.
- Exported PDF, Word, Excel, CSV, and Markdown with citations, rupee support, and spreadsheet formula protection. Ruff passed. Pytest reported 75 passed, 21 skipped, and one dependency warning.
- Added direct file-request detection and document generation with citation validation and strong-model quota fallback.
- Enforced fixed refusal messages and refusal precedence. Added a resumable answers eval. Ruff passed. Pytest reported 35 passed, 61 skipped, and one dependency warning.
- Added one-request structured answers with retrieved citations, isolated context blocks, and a terminal demo. Ruff passed. Pytest reported 27 passed, 68 skipped, and one dependency warning.
- Added Gemini structured output, a timeout, bounded retries, and sanitized errors. The client test used a fake provider.
- Added BM25 search, reciprocal rank fusion, and the comparison command. Ruff passed. Pytest reported 17 passed, 77 skipped, and one dependency warning.
- Added retrieval hit rates at 1, 3, and 5 and a missed-question list. Ruff passed. Pytest reported 15 passed, 79 skipped, and one dependency warning.
- Finished stage 2 local code and tests. Ruff passed. Pytest reported 14 passed, 80 skipped, and one dependency warning. Live preparation and the Colab index remain open.
- Updated the Colab notebook to hash the exact uploaded chunks and download the embedding metadata alongside the array.
- Added the prepare and verified load commands. The load fixture rejected mismatched chunks, preserved the old index on refusal, and replaced it with a fresh collection on success.
- Made SEBI downloads resumable and carried fetch times through parsing, chunks, and Chroma metadata. Legacy records retain an unknown fetch time until refreshed.
- Made Zerodha and AMFI article scraping resumable with default headers, robots rules, and UTC fetch timestamps. The resume fixture passed.
- Backed up all 31 data files and stopped tracking `data/`. Rechecked that every local file matches the backup.
- Finished stage 1 and removed the obsolete camera error log. Ruff passed. Pytest reported 11 passed, 80 skipped, and one dependency warning.
- Applied and tested the embedding sequence length limit before encoding.
- Kept SEBI tables out of prose extraction, saved directory titles, and excluded non-investor FAQs. Two fixture tests passed.
- Repaired structural chunking for long answers, tables, and overlap. All seven stage 1 acceptance tests passed when run directly.
- Renamed the retrieval package, shared model and store settings, and returned Chroma chunk IDs. Three focused acceptance tests passed.
- preflight passed
One line per finished task, newest first.
