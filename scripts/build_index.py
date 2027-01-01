"""Prepare the corpus or load the matching Colab embeddings."""

import argparse

import requests

from src.embed import vector_store
from src.ingestion import chunk, clean, parse_sebi_pdfs, scrape_amfi, scrape_sebi, scrape_zerodha


def prepare() -> int:
    failures = []
    for name, scrape in (
        ("Zerodha", lambda: scrape_zerodha.run(limit=None)),
        ("AMFI", scrape_amfi.run),
        ("SEBI", scrape_sebi.run),
    ):
        try:
            scrape()
        except requests.HTTPError as error:
            failures.append(f"{name}: HTTP {error.response.status_code}")
        except requests.RequestException as error:
            failures.append(f"{name}: {type(error).__name__}")
        except PermissionError:
            failures.append(f"{name}: permission denied")

    if parse_sebi_pdfs.MANIFEST_PATH.exists():
        parse_sebi_pdfs.run()
    clean.run()
    chunk.run()
    for failure in failures:
        print(f"Source incomplete: {failure}")
    return int(bool(failures))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "load"))
    if parser.parse_args().command == "prepare":
        return prepare()
    vector_store.build(verify=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
