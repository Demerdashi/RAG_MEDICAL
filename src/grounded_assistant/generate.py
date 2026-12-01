"""Grounded answer generation via Claude (Anthropic API) + refusal gate."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import anthropic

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
    refusal_type: str | None  # "uncovered" | "clinical_advice" | "model_refusal" | None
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

    answer, model_refused = _claude_generate(q, chunks)
    if model_refused:
        # Claude's safety classifiers declined (stop_reason == "refusal"):
        # surface it as the fixed uncovered refusal so the output stays testable.
        return AnswerResult(
            question=q,
            answer=uncovered_refusal(),
            refused=True,
            refusal_type="model_refusal",
            retrieved=chunks,
        )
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


@lru_cache(maxsize=1)
def _get_client() -> anthropic.Anthropic:
    key = get_settings().anthropic_api_key
    if key is not None and key.get_secret_value():
        return anthropic.Anthropic(api_key=key.get_secret_value())
    # Falls back to ANTHROPIC_API_KEY in the process env or an `ant auth login` profile.
    return anthropic.Anthropic()


def _claude_generate(question: str, chunks: list[RetrievedChunk]) -> tuple[str, bool]:
    """Return (answer_text, model_refused)."""
    settings = get_settings()
    context = _format_context(chunks)
    user = (
        f"Retrieved passages:\n{context}\n\n"
        f"Question: {question}\n\n"
        "Answer using only the passages. Cite every sentence as [doc_id p.N]."
    )
    try:
        # Server-side fallback re-runs the request on another model if a
        # safety classifier declines (beta; routes by refusal category).
        response = _get_client().beta.messages.create(
            model=settings.anthropic_model,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": settings.anthropic_effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.AuthenticationError as exc:
        raise RuntimeError(
            "Anthropic authentication failed. Set ANTHROPIC_API_KEY in .env "
            "or run `ant auth login`."
        ) from exc
    except anthropic.RateLimitError as exc:
        raise RuntimeError(f"Anthropic rate limit hit ({exc.message}). Retry later.") from exc
    except anthropic.APIStatusError as exc:
        raise RuntimeError(
            f"Anthropic API error {exc.status_code}: {exc.message} "
            f"(request id {exc.request_id})"
        ) from exc
    except anthropic.APIConnectionError as exc:
        raise RuntimeError(f"Could not reach the Anthropic API ({exc}).") from exc

    if response.stop_reason == "refusal":
        return "", True

    # Thinking blocks are skipped; only the visible answer text is kept.
    text = "".join(b.text for b in response.content if b.type == "text")
    return text.strip(), False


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