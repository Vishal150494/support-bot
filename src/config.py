from pathlib import Path

DB_DIR = Path(__file__).resolve().parents[1] / "data" / "vectordb"
COLLECTION_NAME = "support-bot"
MODEL_ID = "Qwen/Qwen3-Embedding-0.6B"
EMBEDDING_INPUT_FORMAT = "title_newline_text"
REPLACED_ADDRESSES = {"scores.gov.in": "scores.sebi.gov.in"}
