"""Chroma retrieval over the medical corpus."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from grounded_assistant.config import COLLECTION_NAME, INDEX_DIR, get_settings
from grounded_assistant.embeddings import embed_query


@dataclass
class RetrievedChunk:
    chunk_id: str
    doc_id: str
    title: str
    page: int
    text: str
    score: float  # cosine similarity (higher is better)

    def citation(self) -> str:
        return f"[{self.doc_id} p.{self.page}]"


def get_collection(create: bool = False):
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(
        path=str(INDEX_DIR),
        settings=ChromaSettings(anonymized_telemetry=False),
    )
    if create:
        try:
            client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
        return client.create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def retrieve(question: str, top_k: int | None = None) -> list[RetrievedChunk]:
    settings = get_settings()
    k = top_k or settings.top_k
    collection = get_collection(create=False)
    if collection.count() == 0:
        return []

    qvec = embed_query(question)
    result: dict[str, Any] = collection.query(
        query_embeddings=[qvec],
        n_results=min(k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    chunks: list[RetrievedChunk] = []
    docs = result.get("documents") or [[]]
    metas = result.get("metadatas") or [[]]
    dists = result.get("distances") or [[]]
    ids = result.get("ids") or [[]]

    for i, doc_text in enumerate(docs[0]):
        meta = metas[0][i] or {}
        # Chroma cosine space returns distance = 1 - cosine_similarity
        distance = float(dists[0][i]) if dists[0] else 1.0
        score = 1.0 - distance
        chunks.append(
            RetrievedChunk(
                chunk_id=ids[0][i],
                doc_id=str(meta.get("doc_id", "")),
                title=str(meta.get("title", "")),
                page=int(meta.get("page", 0)),
                text=doc_text or "",
                score=score,
            )
        )
    return chunks


def top_score(chunks: list[RetrievedChunk]) -> float:
    if not chunks:
        return 0.0
    return max(c.score for c in chunks)