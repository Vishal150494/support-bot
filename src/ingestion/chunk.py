"""Splits cleaned documents into overlapping chunks with per-chunk metadata.

Recursive structural splitting: paragraph > line > sentence > word.
Tables repeat their header and split answers repeat their question.

Input:  data/processed/cleaned.jsonl
Output: data/processed/chunks.jsonl
  {chunk_id, text, source_domain, source_category, source_url, alternate_urls, title, fetched_at}
"""

import hashlib
import json
import re
import unicodedata
from pathlib import Path

CLEANED_FILE = Path(__file__).parents[2] / "data" / "processed" / "cleaned.jsonl"
OUTPUT_FILE = Path(__file__).parents[2] / "data" / "processed" / "chunks.jsonl"

CHUNK_TOKENS = 500
OVERLAP_TOKENS = 50
# Coarse-to-fine separator hierarchy
SEPARATORS = ["\n\n", "\n", ". ", " "]
_LINK_CUE = re.compile(r"(?:\b(?:see|and|or|refer to|visit|read|check)|,)\s*$", re.I)
_CODE_FIELD = re.compile(r"^\w+:\s")


def _tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text[:40]


def _paragraph_lines(text: str) -> list[tuple[str, bool]]:
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        question = line.endswith("?")
        if question and lines and _LINK_CUE.search(lines[-1][0]):
            previous, _ = lines.pop()
            # Keep the line break in copied error messages such as an error_type field.
            separator = "\n" if _CODE_FIELD.match(line) else " "
            lines.append((previous + separator + line, False))
        else:
            lines.append((line, question))
    return lines


def _blocks(text: str):
    """Yield ordinary text, individual Q&A pairs, and contiguous table rows."""
    lines = _paragraph_lines(text)
    plain = []
    i = 0
    while i < len(lines):
        line, question = lines[i]
        table = " | " in line
        if not (table or question):
            plain.append(line)
            i += 1
            continue
        if plain:
            yield "", "\n".join(plain)
            plain.clear()
        start = i
        i += 1
        while i < len(lines):
            next_line, next_question = lines[i]
            if table:
                if " | " not in next_line:
                    break
            elif " | " in next_line or next_question:
                break
            i += 1
        yield line, "\n".join(value for value, _ in lines[start + 1:i])
    if plain:
        yield "", "\n".join(plain)


def _recursive_split(text: str, seps: list[str], max_chars: int) -> list[str]:
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    if not seps:
        return [text[i:i + max_chars] for i in range(0, len(text), max_chars)]

    sep, *rest = seps
    if sep == ". ":
        pieces = re.split(r"(?<=\.) ", text)
        sep = " "
    else:
        pieces = text.split(sep)
    chunks = []
    buf = ""
    for piece in pieces:
        candidate = buf + sep + piece if buf else piece
        if len(candidate) <= max_chars:
            buf = candidate
            continue
        if buf.strip():
            chunks.append(buf.strip())
        if len(piece) > max_chars:
            chunks.extend(_recursive_split(piece, rest, max_chars))
            buf = ""
        else:
            buf = piece
    if buf.strip():
        chunks.append(buf.strip())
    return chunks


def _attach_question(pieces: list[str], question: str) -> None:
    if not pieces:
        return
    limit = CHUNK_TOKENS * 4
    if len(pieces[-1]) + len(question) + 1 <= limit:
        pieces[-1] += "\n" + question
        return
    context = next((line for line in reversed(pieces[-1].splitlines()) if not line.endswith("?")), pieces[-1])
    tail = " ".join(context.split()[-12:])[-80:]
    parts = _recursive_split(question, SEPARATORS, limit - len(tail) - 1)
    pieces.extend(f"{tail}\n{part}" for part in parts)


def _merge_short(pieces: list[str]) -> list[str]:
    merged = []
    for piece in pieces:
        if merged and min(len(piece), len(merged[-1])) < 100:
            combined = f"{merged[-1]}\n{piece}"
            if len(combined) <= CHUNK_TOKENS * 4:
                merged[-1] = combined
                continue
        merged.append(piece)
    return merged


def split_into_chunks(text: str) -> list[str]:
    result = []
    overlap = ""
    for prefix, body in _blocks(text):
        if prefix.endswith("?") and " | " not in prefix and not body.strip():
            _attach_question(result, prefix)
            overlap = ""
            continue
        # shortcut: a prefix as large as the budget falls back to plain text, revise if sources contain such headers.
        if len(prefix) + 1 >= CHUNK_TOKENS * 4:
            body = f"{prefix}\n{body}"
            prefix = ""
        if prefix:
            budget = CHUNK_TOKENS * 4 - len(prefix) - 1
            separators = SEPARATORS[1:] if " | " in prefix else SEPARATORS
            pieces = _recursive_split(body, separators, budget)
            result.extend(f"{prefix}\n{piece}" for piece in pieces)
            if not pieces:
                result.append(prefix)
            overlap = ""
            continue
        for piece in _recursive_split(body, SEPARATORS, CHUNK_TOKENS * 4):
            result.append(f"{overlap}\n{piece}" if overlap else piece)
            tail = piece[-(OVERLAP_TOKENS * 4 - 1):]
            if len(tail) < len(piece) and not piece[-len(tail) - 1].isspace():
                tail = re.sub(r"^\S+", "", tail)
            overlap = tail.strip()
    return _merge_short(result)


def run() -> None:
    if not CLEANED_FILE.exists():
        raise FileNotFoundError(
            f"Run clean.py first — cleaned file not found: {CLEANED_FILE}"
        )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    unique = {}
    next_index = {}
    copies = 0
    with CLEANED_FILE.open(encoding="utf-8") as f_in:
        for line in f_in:
            record = json.loads(line)
            title_slug = _slug(record.get("title", "untitled"))
            domain = record.get("source_domain", "unknown")
            url = record["source_url"]
            url_hash = hashlib.md5(url.encode()).hexdigest()[:6]
            for chunk_text in split_into_chunks(record["text"]):
                if chunk_text in unique:
                    copies += 1
                    first = unique[chunk_text]
                    if url != first["source_url"] and url not in first["alternate_urls"]:
                        first["alternate_urls"].append(url)
                    continue

                idx = next_index.get(url, 0)
                next_index[url] = idx + 1
                unique[chunk_text] = {
                    "chunk_id": f"{domain}_{title_slug}_{url_hash}_{idx:03d}",
                    "text": chunk_text,
                    "source_domain": record["source_domain"],
                    "source_category": record["source_category"],
                    "source_url": url,
                    "alternate_urls": [],
                    "title": record["title"],
                    "fetched_at": record.get("fetched_at"),
                }

    with OUTPUT_FILE.open("w", encoding="utf-8") as f_out:
        for record in unique.values():
            f_out.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"Done. {len(unique)} chunks written to {OUTPUT_FILE}; collapsed {copies} identical copies")


if __name__ == "__main__":
    run()
