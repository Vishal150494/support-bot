# Investor Support

A support chat for Indian retail investors. It answers questions about broker platform mechanics and securities rules using Zerodha, AMFI, and SEBI sources. Answers link to the retrieved sources. Ask in chat to turn an answer into a PDF, Word document, PowerPoint presentation, Excel workbook, CSV, or Markdown file. It refuses investment advice and requests that require live market data.

```mermaid
flowchart LR
  Sources[Zerodha, AMFI, SEBI] --> Corpus[Parse and chunk]
  Corpus --> Index[Embed in Colab and load Chroma]
  Chat[Chat or terminal] --> Search[Retrieve support sources]
  Index --> Search
  Search --> Model[Gemini answer and refusal check]
  Model --> Answer[Cited answer or refusal]
  Answer --> Files[Optional document export]
```

## Set up locally

Install Git, Poetry, and a supported Python version from [pyproject.toml](pyproject.toml).

```sh
git clone https://github.com/Vishal150494/support-bot.git
cd support-bot
poetry install --without ml
poetry run python scripts/build_index.py prepare
```

Preparation fetches the corpus from the source sites. It can take a while and resumes from saved records when rerun. Resolve any reported incomplete sources before embedding.

Open [the Colab notebook](notebooks/embed_colab.ipynb), select the T4 GPU runtime, and run the cells in order. Upload `data/processed/chunks.jsonl`. Download `embeddings.npy` and `embeddings.meta.json` into `data/processed/` beside the exact chunks file you uploaded.

```sh
poetry run python scripts/build_index.py load
poetry install
```

Copy `.env.example` to `.env` and set `GEMINI_API_KEY` locally, or provide it in the application's environment. To enable the optional Cloudflare backup, also set `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`. The app runs with Gemini alone when those backup settings are absent. Then start the chat and open [localhost](http://127.0.0.1:8000).

```sh
poetry run uvicorn src.api.main:create_default_app --factory --no-proxy-headers --no-access-log
```

For a terminal chat, run `poetry run python scripts/demo.py`.

## Evaluation and limits

Hybrid search is the default. On the local evaluation set it retrieved an expected source in the top five for 29 of 30 questions. Vector search covered 28 of 30. [Evaluation report](eval/report.md)

The earlier live answer run measured 26 of 30 answers with an expected source and 10 of 10 refusals with the expected reason. Those results predate the current search, answer context, and file changes. [Evaluation report](eval/report.md)

The saved round-two run scored 29 of 30 answers with an expected source after counting alternate URLs, and 10 of 10 refusals with the expected reason. These answers were generated before the answer-readability changes. Question `q26` remains a miss because its valid sources are outside the expected list. [Evaluation report](eval/report.md)

- The corpus is a snapshot. Broker procedures and regulatory sources can change.
- Citations identify retrieved sources. Check consequential details against the linked source.
- Download handles are tied to the visitor's cookie. Chat content, the answer cache, and files are held in memory and a server restart clears them. Model and visitor counters persist in SQLite.
- Keep personal details out of the chat. The web app sends questions and retrieved passages to Gemini.
