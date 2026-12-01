"""Local embedding model wrapper (sentence-transformers)."""

from __future__ import annotations

from functools import lru_cache
from typing import Sequence

from grounded_assistant.config import get_settings


@lru_cache(maxsize=1)
def get_embedder():
    from sentence_transformers import SentenceTransformer

    settings = get_settings()
    return SentenceTransformer(settings.embedding_model)


def embed_texts(texts: Sequence[str], batch_size: int = 32) -> list[list[float]]:
    model = get_embedder()
    vectors = model.encode(
        list(texts),
        batch_size=batch_size,
        show_progress_bar=len(texts) > 32,
        normalize_embeddings=True,
    )
    return [v.tolist() for v in vectors]


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]