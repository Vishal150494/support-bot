# Progress

**Status:** in progress
**Stage and branch:** 1, `repair`
**Next task:** open the stage 1 pull request, then start stage 2 on `scrapping`

## Needs Vishal
None.

## Plan issues
None.

## Results
Eval numbers go here, with the date and the command that produced them.

## Done
- Finished stage 1 and removed the obsolete camera error log. Ruff passed. Pytest reported 11 passed, 80 skipped, and one dependency warning.
- Applied and tested the embedding sequence length limit before encoding.
- Kept SEBI tables out of prose extraction, saved directory titles, and excluded non-investor FAQs. Two fixture tests passed.
- Repaired structural chunking for long answers, tables, and overlap. All seven stage 1 acceptance tests passed when run directly.
- Renamed the retrieval package, shared model and store settings, and returned Chroma chunk IDs. Three focused acceptance tests passed.
- preflight passed
One line per finished task, newest first.
