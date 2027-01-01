# Progress

**Status:** in progress
**Stage and branch:** 2, `scrapping`
**Next task:** verify the live corpus and current SEBI and AMFI expense-ratio sources

## Needs Vishal
- After corpus preparation finishes, open `notebooks/embed_colab.ipynb` in Colab, select a T4 GPU, and run the cells in order. Upload `data/processed/chunks.jsonl` when prompted. Download `embeddings.npy` and `embeddings.meta.json` into `data/processed/` beside the uploaded chunks file. Let Codex know when both files are in place so it can run `poetry run python scripts/build_index.py load`.

## Plan issues
None.

## Results
Eval numbers go here, with the date and the command that produced them.

## Done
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
