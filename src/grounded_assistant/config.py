from __future__ import annotations

from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root (repo checkout)
ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
PDF_DIR = DATA_DIR / "pdfs"
INDEX_DIR = DATA_DIR / "index"
TEXT_DIR = DATA_DIR / "text"
MANIFEST_PATH = DATA_DIR / "manifest.json"
EVAL_DIR = ROOT / "eval"
QUESTIONS_PATH = EVAL_DIR / "questions.jsonl"
RESULTS_MD_PATH = EVAL_DIR / "results.md"
RESULTS_JSON_PATH = EVAL_DIR / "results.json"

COLLECTION_NAME = "medical_corpus"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Read from .env too; the SDK also falls back to the process env / `ant auth login`.
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-opus-5-5"
    # low | medium | high | xhigh | max (Opus 5.5 defaults to medium; set explicitly)
    anthropic_effort: str = "medium"
    retrieval_threshold: float = 0.42
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    top_k: int = 6
    chunk_size: int = 700
    chunk_overlap: int = 120


def get_settings() -> Settings:
    return Settings()