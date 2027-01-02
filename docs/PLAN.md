# Plan

Nine stages. Each has a branch, a list of work and a check. Acceptance tests in `tests/acceptance/` cover the
interfaces named here, so names, arguments and return fields must match exactly. Everything else is your choice.

| Stage | Branch | Waits for |
|---|---|---|
| 1 Repair | `repair` | nothing |
| 2 Data | `scrapping` | 1; the index then waits for Vishal's Colab run |
| 3 Retrieval eval | `eval` | 1; its result waits for the index |
| 4 Hybrid search | `retriev` | 3; the keep-or-drop decision waits for the index |
| 5 Answers | `generation` | 1; its live check waits for the index and the Gemini key |
| 6 Guardrail | `guardrail` | 5; same live check |
| 7 Documents | `documents` | 6 |
| 8 App | `api` | 7 |
| 9 Report | `report` | everything above |

**Branches.** Use exactly these names and no others. Each starts from the branch of the stage before it; `repair` starts
from `generation`, which already holds Vishal's system prompt. Three names exist already, so move them forward before
switching to them:

| Before stage | Run |
|---|---|
| 2 | `git fetch . repair:scrapping`, then `git switch scrapping` |
| 4 | `git fetch . eval:retriev`, then `git switch retriev` |
| 5 | `git fetch . retriev:generation`, then `git switch generation` |

Never switch to one of them first: their old versions still track `data/`, so Git would overwrite and then delete the
local data files. If the fetch is refused, stop and ask Vishal. For the other stages use `git switch -c <name>`.

**While something waits for Vishal,** finish the code with fakes, list the open check under "Needs Vishal", and move
on. A stage counts as finished for `docs/stages-done.txt` when its code and tests are done. Run waiting checks as soon
as they become possible, on the newest stage branch. Stage 9 can't finish until no check is open.

**Fixed decisions**
- Embeddings: `Qwen/Qwen3-Embedding-0.6B`. Vector store: ChromaDB.
- Questions use `gemini-3.5-flash-lite`. Documents use `gemini-3.8-flash` while its daily quota lasts, then Flash-Lite.
  Both go through `google-genai`.
- **Backup:** Cloudflare Workers AI with `@cf/openai/gpt-oss-120b`. A different company runs it, so an outage at Google
  doesn't stop the app. On 2 January 2027 it scored 29/30 answers and 10/10 refusals on our evaluation, like Gemini.
- Free tier only. One model request per question, with the guardrail inside that request. Another service is asked only
  when the first one fails.
- Several users at once, no accounts, no personal data stored.
- Git holds code only. Its history isn't rewritten.

---

## Stage 1: Repair

1. Rename `src/retieval` to `src/retrieval` and update references.
2. `src/config.py` holds `DB_DIR`, `COLLECTION_NAME` and `MODEL_ID`. Other modules read them from `config` when they
   are used, not at import.
3. `retriever.search_text(query, n_results=5, where=None)` also returns `chunk_id`.
4. Importing `src.retrieval.retriever` must not import `sentence_transformers` or touch `sys.stdout`. Load the model
   inside `_get_model()`.
5. `chunk.split_into_chunks(text) -> list[str]`:
   - Every piece of a split Q&A answer starts with its question and fits `CHUNK_TOKENS`, question included.
     (Today this rule never runs: blank lines are removed before the text is split on them.)
   - A long table splits into pieces that each repeat the header row, also when ordinary text comes before it.
   - Overlap joins with a newline, and is never added in front of a table header or repeated question.
   - No piece exceeds `CHUNK_TOKENS + OVERLAP_TOKENS`, and no words are lost.
6. `parse_sebi_pdfs.py`: table text is stored once, as rows. Text outside tables is kept.
7. `scrape_sebi.py` saves the directory page's link text as `title` in the manifest, and the parser uses it. An old
   manifest without titles still works. Skip documents for fund intermediaries, exchange members and settlement
   applicants, using an exclusion list next to `WANTED`.
8. `embed.py` applies `MAX_SEQ_LEN` to the model.
9. Delete `Error_multiple_camera.txt`.

Don't touch `data/` in this stage: the saved chunks, embeddings and index must stay matched until stage 2.

**Check:** stage 1 acceptance tests, plus your unit tests for items 6 to 8 using small invented fixtures.

## Stage 2: Data

1. Copy `data/` to `data-backup/` in the repo folder. Git already ignores that name. Never delete it.
2. Add `/data/` to `.gitignore` and run exactly `git rm -r --cached data`. The files must remain on disk. After this commit,
   don't switch to a branch that still tracks `data/`: Git would delete the files when you switch back.
3. Scrape all Zerodha articles from the sitemap, plus AMFI and SEBI. Keep the 1.5 second delay and robots rules. Make
   the scrape resumable: save each article as it arrives and skip saved ones on the next run.
4. Record `fetched_at` on every record, and carry it to the chunks and the index.
5. Look for current SEBI and AMFI pages on the mutual fund rules in force since 1 April 2026 (Base Expense Ratio).
   If the sources still describe the older rules, say so under "Results".
6. `scripts/build_index.py` with two commands: `prepare` (scrape, parse, clean, chunk) and `load` (check the
   embeddings, then rebuild the Chroma collection from empty so old chunks disappear).
7. Update `notebooks/embed_colab.ipynb`: Vishal uploads `chunks.jsonl` and downloads `embeddings.npy` and
   `embeddings.meta.json`, which holds the SHA-256 of that `chunks.jsonl`, the model id and the row count. `load`
   refuses files that don't match.
8. Under "Needs Vishal", write the exact Colab steps and where to put the two files.

**Check:** `poetry run python scripts/build_index.py prepare` finishes, and every source in `eval/questions.json`
exists in the scraped data. List any that don't under "Plan issues". Your unit tests cover resuming a scrape and
rejecting mismatched embeddings.

## Stage 3: Retrieval eval

1. `eval/__init__.py` and `eval/run_retrieval.py` with `hit_rate(questions, search, k=5) -> float`. Only questions with
   `expected == "answer"` count. A question is a hit when any of its top `k` results matches one of its `sources`.
2. A source matches only the whole final part of a URL: the last path segment without `.pdf`, or the `zoneName` value.
3. A command that prints hit rate at 1, 3 and 5, and lists the missed questions.

**Check:** acceptance test. Once the index exists, record the numbers under "Results".

## Stage 4: Hybrid search

1. `src/retrieval/hybrid.py`:
   - `reciprocal_rank_fusion(rankings: list[list[str]], k=60) -> list[str]`
   - `KeywordIndex(chunks)` with `search(query, n_results=5) -> list[str]`. It returns chunk ids, ignores case, and
     returns nothing when no word matches.
   - `search(query, n_results=5) -> list[dict]`, with the same fields as `search_text`. Fuse at least the top 30 of each
     ranking, then cut to `n_results`.
   - The keyword index also covers the words in the last part of `source_url` and every `alternate_urls` entry. Zerodha
     puts an article's question there, and merged copies would lose theirs otherwise.
2. Compare both searches with stage 3's command. Hybrid becomes the default only if hit rate at 5 improves, or stays
   equal while hit rate at 1 improves. Otherwise vector search stays the default. Record both sets of numbers.
3. Set the default search in one place. The app, the demo and both evals use it.

**Check:** acceptance tests, then the recorded comparison.

## Stage 5: Answers

1. `src/generation/llm.py`:
   - `LLMError`, and `QuotaExceeded(LLMError)`.
   - `GeminiLLM` with `generate_json(*, model, system, prompt, schema) -> dict`. It reads `GEMINI_API_KEY` from the
     environment or `.env`, uses structured output and a timeout, and retries only temporary failures, at most twice.
     Provider errors become `LLMError` without keys or raw details.
2. `src/generation/answer.py`: `answer_question(question, *, llm, search) -> Answer`, where `search` is called as
   `search(query, n_results=...)`.
   - `Answer`: `status` ("answered" or "refused"), `refusal_reason`, `message`, `segments`
   - segment: `text`, `citations`; citation: `chunk_id`, `title`, `url`, `source_domain`
   - `ModelUnavailable(LLMError)`: a timeout, a connection problem, or a temporary error (408, 500, 502, 503, 504).
   - With a backup configured, `GeminiLLM` makes one attempt per question instead of three, because asking the backup is
     better than asking an overloaded service again.
   - `src/generation/cloudflare.py`: `CloudflareLLM`, with the same `generate_json`. It ignores `model`.
     - It reads `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` from the environment or `.env`, and raises `LLMError`
       if one is missing or the account id isn't 32 hexadecimal characters. Add both empty names to `.env.example`.
     - It uses `requests` to post to `https://api.cloudflare.com/client/v4/accounts/<id>/ai/v1/chat/completions` with the
       token in the `Authorization` header. Never follow a redirect.
     - Send `reasoning_effort: "low"`, `max_tokens: 6000` (Cloudflare's default of 256 cuts replies off), and
       `response_format` of type `json_schema` with `strict: true`. Strict replies need every object to list all its
       properties as required, set `additionalProperties` to false, and have no defaults.
     - One attempt: 30 seconds for a question, 60 for a document. Error code 3036 in the JSON body means that the daily
       allowance is used up: `QuotaExceeded`. Any other 429 is `ModelUnavailable`, and so are the temporary errors above.
       Everything else is `LLMError`. A cut-off or invalid reply is `InvalidReply`. Log the status and the numeric error
       codes only, never the body, the address or the token.
3. The model replies with `answerable`, `refusal_reason` and `answer_segments` (each `text` and `chunk_ids`). Validate
   it; anything malformed raises `LLMError`.
4. Titles and URLs come only from the retrieved chunks. Drop unknown chunk ids, then claims with no source left. If
   nothing remains, refuse with `not_in_knowledge_base`. If search finds nothing, refuse without calling the model.
5. Use the top 8 search results. Put each chunk in one `<context_chunk id="...">` block. Chunks from SEBI addresses such
   as `faqfiles/oct-2024/` also get `published="2024-10"`. Tell the model to prefer the later one when chunks disagree.
   `src/config.py` holds `REPLACED_ADDRESSES`, starting with `scores.gov.in` to `scores.sebi.gov.in`; apply it to chunk
   text before the model sees it. Remove anything in its title or text that could open or
   close such a block.
6. Start from the existing system prompt in `src/generation/prompt.py`.
   **Clean what the model writes** before anyone sees it, in answers and in files (titles, headings, labels, paragraphs
   and table cells). Remove text in `【】`, ids of the retrieved chunks with any brackets around them, and `**`. At the
   start of a paragraph, also remove a bullet sign, and in a step its number ("2.", "2)" or an emoji number). Text such as
   "0.15% of the premium" or "3:25 PM" must stay as it is.
7. `scripts/demo.py`: a command-line chat that survives errors.

**Check:** acceptance tests. Live, once possible: ask 10 of the answerable eval questions and record the results.

## Stage 6: Guardrail

1. Refusal reasons: `investment_advice`, `requires_current_data`, `out_of_scope`, `not_in_knowledge_base`.
2. The same single request decides the reason. Our code supplies a fixed, polite message for each.
3. A reply that gives a refusal reason together with an answer is a refusal. An unknown reason never shows an answer.
4. `eval/run_answers.py`: runs all 40 questions, saves each result so it can resume, and reports how many refusals and
   answers were correct. With `--backup` it uses only `CloudflareLLM` and saves to `data/eval/answers-backup.json`.

**Check:** acceptance tests. Live, once possible: all 10 refusal questions are refused. Record any wrong reason and any
answerable question that was refused.

## Stage 7: Documents

A document is a file built around an answer the user already has. Someone asks "What is a SIP for beginners?", reads
the answer, then says "I'd like this nicely formatted in a PDF." The file presents that answer as a clear, structured
document. It may add closely related facts from the same sources, but it doesn't start new research.

**A file contains only the content.** It never contains the user's question, request or any part of the conversation.

1. `src/documents/intent.py`: `requested_format(message) -> str | None`, by fixed rules without a model call.
   - "pdf"; "docx" for Word; "pptx" for PowerPoint, PPT, slides or presentation; "xlsx" for Excel or spreadsheet;
     "csv"; "md" for Markdown. "document", "file", "artifact" or "download" with no named format mean "pdf".
   - People ask in many ways: "create a CSV", "I would like to have this response in a PDF", "can I get that as
     slides". The request may come in the second sentence of a message.
   - Returns `None` for questions that only mention such words, for example "What documents do I need?", "How do I
     download my tax statement as a PDF?" or "Give me the steps to download the contract note as a PDF". When unsure,
     return `None`: stage 8 has a second check.
2. `src/documents/writer.py`: `write_document(request, *, format, question, answer, llm, search) -> Document`
   - `question` and `answer` are the previous question and its `Answer`, or both `None` if there is none. Then treat
     `request` as the question.
   - `Document`: `status` ("written" or "refused"), `refusal_reason`, `message`, `title`, `sections`
   - section: `heading`, `paragraphs`, `table` (or `None`); paragraph: `text`, `kind`, `label`, `citations`
   - `kind` is "text", "bullet", "step" or "figure". `label` is a short name for a bullet, or the number of a figure.
     Both are optional in the model's reply. When missing, they are "text" and "".
   - table: `columns`, `rows`; row: `cells`, `citations`
   - If the previous answer was a refusal, refuse with the same reason and don't call the model.
   - If there is an answer, its topic is already accepted. Tell the model that the request only says how to present it, so
     "Put this in a Word document" is never off-topic. If it still refuses with `out_of_scope`, ask the small model once
     more and accept that result. Other refusals stand, for example when the request asks for advice.
3. One model request per document. Search with the previous question, and send the chunks, the previous answer and the
   request, under the same data-block rules as stage 5. Tell the model to:
   - write a descriptive title that isn't the user's question, and short headings;
   - put plain numbers in table cells and the unit in the column name, such as "Rate (%)";
   - put each step, bullet or example in its own paragraph, with no line breaks, numbers or chunk ids in the text;
   - follow the format's guide, which decides when to use steps, bullets, figures and tables.
     `src/documents/guides/<format>.md` has one guide per format, written by Claude and approved by Vishal. Add only the
     "Content" part of the requested guide to the system prompt. The "Design" part is for the code in step 6, because
     the model never draws the file.
4. Use `gemini-3.8-flash`. If it raises `LLMError`, try once with `gemini-3.5-flash-lite`. The app then adds the backup
   (stage 8, step 4).
5. The model replies with `answerable`, `refusal_reason`, `title` and `sections`: `heading`, `paragraphs` (`text`,
   `kind`, `label`, `chunk_ids`) and `table` (`columns`, and `rows` of `cells` and `chunk_ids`) or null. Apply stage
   5's citation rules to every paragraph and row. Drop rows with the wrong number of cells, then empty tables and
   sections. If nothing remains, refuse with `not_in_knowledge_base`. A malformed reply raises `LLMError`. If the title
   repeats the question or the request (ignoring case, spacing and punctuation), use the first heading that doesn't, or
   "Support guide". Replace such a heading with "Overview". The model's promise isn't enough here.
6. `src/documents/export.py`: `export(document, format) -> bytes`. Follow the "Design" part of each guide. **Vishal has
   approved the look.** Adapt `docs/design/reference_export.py`, and compare your output with the samples beside it.
   - Every format shows labels, for example "Stock SIP: Set up on Kite."
   - PDF, Word, PowerPoint and Markdown: no citation marks in the text or under tables. One source list at the end
     names each source once, with the article title as a link. Raw web addresses are never printed in a PDF, Word or
     PowerPoint file. This replaces the citation marks in the design samples.
   - PDF fonts: IBM Plex Sans, with DejaVu Sans for missing characters.
   - CSV: only the tables, columns first. Without a table, one row per paragraph. No source addresses, unless the
     request asks for sources: then a last "Source" column names each address once, on the first row that uses it.
     UTF-8 with a byte order mark.
   - Excel: one sheet per table with real numbers, a "Notes" sheet for the text, and a last "Sources" sheet.
   - A paragraph whose text only repeats words of its label and section heading is filler: show the label as a plain
     item instead.
   - CSV and Excel: when the previous answer says what a rate is a percentage of ("0.15% of the premium"), the file
     must keep that word. If it is missing, ask the small model once more, then raise `LLMError`.
   - Labels are words for the reader. Turn `_` into spaces and start with a capital letter. Drop a label such as "step1".
     If the text starts by repeating its label ("Futures: Futures – 0.05%"), remove the repetition and its separator.
   - CSV and Excel text must not run as a formula. Put an apostrophe in front, except for plain numbers.
   - Markdown: escape HTML from the model.

**Check:** acceptance tests. Then render a PDF, a Word file and a presentation to images and look at every page for
cut-off, overlapping or crowded text.

## Stage 8: App

1. `src/api/settings.py`: `Settings` with `database_path`, `requests_per_minute`, `requests_per_day`,
   `strong_requests_per_day`, `questions_per_visitor_per_day`, `questions_per_address_per_day`,
   `documents_per_visitor_per_day` and `max_wait_seconds`. Defaults: 10, 450, 18, 15, 100, 5 and 60. These stay below
   the free limits third parties report; note under "Needs Vishal" that he should compare them with his limits in
   Google AI Studio. Also `pause_seconds`, default 120 (step 4).
2. `strong_requests_per_day` limits `gemini-3.8-flash`, whose free quota is much smaller (about 20 a day). When it is
   used up, the limiter raises `QuotaExceeded` for that model only, so documents continue on Flash-Lite.
3. `src/api/main.py`: `create_app(*, llm, search, settings, backup=None) -> FastAPI`. The real app passes a
   `CloudflareLLM` as `backup` when its two settings are in `.env`, and works as before without them.
   - `POST /api/ask` with `question` and optional `previous_answer_id`. Normally returns the `Answer` fields plus
     `kind: "answer"` and a new random `answer_id`. If `requested_format` finds a format, it makes a document instead and
     returns `kind: "document"`, `status`, `message`, `refusal_reason`, `title`, `format` and `document_id` (null if
     refused).
   - Second check for unusual wording: the answer model's reply has an optional `file_request` ("none", or one of the six
     formats). If it names a format and there is a previous answer, make the document. Never save such a reply.
   - Without a previous answer, ignore `file_request` and return the answer as usual.
   - There is no other way to start a document, so remove `POST /api/documents`.
   - `GET /api/documents/{document_id}`: the file, as an attachment. Build the file name from the title, using letters,
     digits, spaces, `_` and `-` only.
   - Answer and document ids work only for the visitor who created them; anyone else gets a 404. Delete both after 24
     hours. Never accept the previous answer's text from the browser.
   - `GET /`: the chat page
4. All Gemini requests share one limiter. Requests wait their turn up to `max_wait_seconds`, then get a 503. Daily
   counts live in SQLite, so a restart doesn't reset them. The limiter doesn't count backup requests: Cloudflare stops by
   itself when the free allowance is used up.
   **When Gemini fails:**
   - If Flash-Lite raises any `LLMError`, or the limiter refuses, send the same request to the backup once.
   - After `ModelUnavailable` or `QuotaExceeded`, pause that model for `pause_seconds`, so that nobody else waits for it.
     While `gemini-3.8-flash` is paused, documents start with Flash-Lite. Between Flash-Lite and the backup, a paused
     one is tried last, never skipped.
   - If everything fails and at least one service was unavailable, raise `ModelUnavailable`. Otherwise raise the last
     error.
5. Errors are JSON with a friendly `message`: 422 bad input (empty or over 500 characters), 429 personal cap reached,
   502 model failure, 503 busy or daily limit reached. Never include provider details.
   - `ModelUnavailable` is a 503: "The AI service is busy. Please try again in a few minutes."
   - The 429 names what ran out and when it resets: "You’ve reached today’s limit for files. It resets at 5:30 AM IST."
     or the same with "questions". Counters change at midnight UTC, which is 5:30 AM in India.
   - **Give the request back:** when a question or file fails because of `ModelUnavailable`, `QuotaExceeded` or a busy
     limiter, undo its visitor and address count. Other failures, refusals and stopped requests still count.
6. Visitors are counted by a random cookie (`HttpOnly`, `SameSite`) and by address. Store the address only as a keyed
   hash, and delete counters after two days. Trust a forwarded address only from a configured proxy.
7. Save answers by normalised question (case and spacing). Reuse them until the index changes. Don't save errors.
8. The page is a chat. **Answers have no download buttons:** a file is made only when the user asks for one. One line in
   the introduction says that they can. The page sends the latest `answer_id` with the next message. A note asks not to
   enter personal details and says that Google or Cloudflare processes the questions. Plain HTML, CSS and JavaScript in
   separate files. Insert all text with `textContent`, and allow only `http` and `https` links. Send
   `Content-Security-Policy: default-src 'self'` and `X-Content-Type-Options: nosniff`.
   - **Sources:** no numbers in the text. Each answer ends with a thin divider, the word "Sources", and one small
     linked label per source (publisher and title), each source once.
   - **Typing:** Enter sends and Shift+Enter adds a line. Enter does nothing while an input method is composing, and
     adds a line on devices used mainly by touch. A hint says so, and is hidden on those devices. The question box stays
     at the bottom of the window.
   - **Focus:** the box shows focus with a darker border, not a thick outline. Buttons and links keep a visible
     keyboard focus. The cursor stays in the box after sending.
   - **Waiting:** a new message scrolls into view at once, with "Working on it. Files can take up to two minutes."
     under it. A Stop button stops waiting and ignores the late reply. The server still finishes, and it still counts
     against the daily limit.
   - **Failure or Stop:** the question goes back into the box if the box is empty.
   - **Copy:** each answer has a Copy button that copies its text and its sources with their addresses.
   - **New chat:** clears the screen, the saved chat and the previous answer.
   - **Refresh:** the chat survives a page refresh in `sessionStorage`, never `localStorage`, so closing the tab
     removes it. Keep at most 50 entries. Treat stored data as untrusted and render it through the same functions. A
     storage error must not break the chat.
   - **Expired answer:** if the server no longer knows the previous answer (404), say "That earlier answer has expired.
     Ask the question again." and forget its `answer_id`.

**Check:** acceptance tests, then run the app and try one question and its PDF in a browser if one is available.

## Stage 9: Report

1. Clear every open check. Run both evals on the final code and write `eval/report.md`: numbers, failures with
   examples, and limits. Report weak results plainly.
2. `README.md`: what it does, a diagram, setup from an empty folder, eval results, and known limits. Every number must
   come from the report.
3. Compare free hosting options that can hold the embedding model in memory, with sources, under "Needs Vishal".
   Don't deploy.

**Check:** follow the README in a fresh folder, up to the Colab step.
