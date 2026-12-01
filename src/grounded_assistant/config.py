from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root: .../Project1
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
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ollama_host: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.1:8b"
    retrieval_threshold: float = 0.42
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    top_k: int = 6
    chunk_size: int = 700
    chunk_overlap: int = 120


def get_settings() -> Settings:
    return Settings()