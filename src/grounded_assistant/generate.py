"""Grounded answer generation via Ollama + refusal gate."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

import httpx

from grounded_assistant.citations import extract_citations
from grounded_assistant.config import get_settings
from grounded_assistant.refuse import (
    CLINICAL_ADVICE_REFUSAL,
    UNCOVERED_REFUSAL,
    clinical_advice_refusal,
    is_clinical_advice_request,
    uncovered_refusal,
)
from grounded_assistant.retrieve import RetrievedChunk, retrieve, top_score

SYSTEM_PROMPT = """You are a grounded medical-knowledge assistant.
You answer ONLY from the retrieved corpus passages provided below.
You do NOT use your own medical knowledge or memory.
You do NOT diagnose, prescribe, or give personal treatment advice.
You give general medical knowledge from the sources, not clinical care.

Rules:
1. Every factual sentence MUST end with a citation of the form [doc_id p.N]
   using only doc_id and page values that appear in the retrieved passages.
2. If the passages do not contain the answer, reply with EXACTLY this line and nothing else:
   REFUSAL: The corpus does not contain enough information to answer this question.
3. Prefer short, clear sentences. Paraphrase the passages; do not invent facts,
   statistics, drug doses, or guidelines that are not in the passages.
4. If passages conflict, say so and cite both.
"""


@dataclass
class AnswerResult:
    question: str
    answer: str
    refused: bool
    refusal_type: str | None  # "uncovered" | "clinical_advice" | None
    retrieved: list[RetrievedChunk] = field(default_factory=list)
    citations: list[str] = field(default_factory=list)


def ask(question: str) -> AnswerResult:
    q = question.strip()
    if not q:
        return AnswerResult(
            question=q,
            answer=uncovered_refusal(),
            refused=True,
            refusal_type="uncovered",
        )

    if is_clinical_advice_request(q):
        return AnswerResult(
            question=q,
            answer=clinical_advice_refusal(),
            refused=True,
            refusal_type="clinical_advice",
        )

    settings = get_settings()
    chunks = retrieve(q)
    if top_score(chunks) < settings.retrieval_threshold:
        return AnswerResult(
            question=q,
            answer=uncovered_refusal(),
            refused=True,
            refusal_type="uncovered",
            retrieved=chunks,
        )

    answer = _ollama_generate(q, chunks)
    # Harden: if model drifted into soft refusal / empty, use fixed string
    if not answer.strip() or _looks_like_soft_refusal(answer):
        answer = uncovered_refusal()
        return AnswerResult(
            question=q,
            answer=answer,
            refused=True,
            refusal_type="uncovered",
            retrieved=chunks,
        )

    if answer.strip() == UNCOVERED_REFUSAL or answer.strip() == CLINICAL_ADVICE_REFUSAL:
        rtype = "clinical_advice" if answer.strip() == CLINICAL_ADVICE_REFUSAL else "uncovered"
        return AnswerResult(
            question=q,
            answer=answer.strip(),
            refused=True,
            refusal_type=rtype,
            retrieved=chunks,
        )

    cites = [c.raw for c in extract_citations(answer)]
    return AnswerResult(
        question=q,
        answer=answer.strip(),
        refused=False,
        refusal_type=None,
        retrieved=chunks,
        citations=cites,
    )


def _looks_like_soft_refusal(text: str) -> bool:
    lower = text.lower()
    markers = [
        "i don't know",
        "i do not know",
        "cannot find",
        "can't find",
        "not enough information",
        "no information in the",
        "passages do not",
    ]
    return any(m in lower for m in markers) and "[" not in text


def _format_context(chunks: list[RetrievedChunk]) -> str:
    blocks: list[str] = []
    for i, c in enumerate(chunks, start=1):
        blocks.append(
            f"Passage {i}:\n"
            f"doc_id={c.doc_id}\n"
            f"title={c.title}\n"
            f"page={c.page}\n"
            f"score={c.score:.3f}\n"
            f"text:\n{c.text}\n"
        )
    return "\n---\n".join(blocks)


def _ollama_generate(question: str, chunks: list[RetrievedChunk]) -> str:
    settings = get_settings()
    context = _format_context(chunks)
    user = (
        f"Retrieved passages:\n{context}\n\n"
        f"Question: {question}\n\n"
        "Answer using only the passages. Cite every sentence as [doc_id p.N]."
    )
    url = f"{settings.ollama_host.rstrip('/')}/api/chat"
    payload = {
        "model": settings.ollama_model,
        "stream": False,
        "options": {"temperature": 0.1},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ],
    }
    try:
        with httpx.Client(timeout=180.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as exc:
        raise RuntimeError(
            f"Ollama request failed ({exc}). "
            f"Install Ollama, pull '{settings.ollama_model}', "
            f"and ensure it is running at {settings.ollama_host}."
        ) from exc

    message = data.get("message") or {}
    content = message.get("content") or data.get("response") or ""
    return str(content).strip()


def result_to_dict(result: AnswerResult) -> dict:
    return {
        "question": result.question,
        "answer": result.answer,
        "refused": result.refused,
        "refusal_type": result.refusal_type,
        "citations": result.citations,
        "retrieved": [
            {
                "chunk_id": c.chunk_id,
                "doc_id": c.doc_id,
                "title": c.title,
                "page": c.page,
                "score": round(c.score, 4),
                "text_preview": c.text[:240],
            }
            for c in result.retrieved
        ],
    }


def format_answer_for_cli(result: AnswerResult) -> str:
    lines = [result.answer, ""]
    if result.retrieved and not result.refused:
        lines.append("Sources used:")
        seen: set[str] = set()
        for c in result.retrieved:
            key = f"{c.doc_id}:{c.page}"
            if key in seen:
                continue
            seen.add(key)
            lines.append(f"  - {c.citation()} {c.title} (score={c.score:.3f})")
    elif result.retrieved and result.refused:
        lines.append(
            f"(top retrieval score={top_score(result.retrieved):.3f} "
            f"below threshold; refused)"
        )
    return "\n".join(lines)