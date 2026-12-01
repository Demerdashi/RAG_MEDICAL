"""Evaluation runner: questions → scores → results.md / results.json."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from grounded_assistant.citations import (
    sentences_with_support,
    validate_citations,
)
from grounded_assistant.config import (
    QUESTIONS_PATH,
    RESULTS_JSON_PATH,
    RESULTS_MD_PATH,
    get_settings,
)
from grounded_assistant.generate import ask
from grounded_assistant.refuse import CLINICAL_ADVICE_REFUSAL, UNCOVERED_REFUSAL


@dataclass
class QuestionCase:
    id: str
    question: str
    bucket: str  # supported | uncovered | advice | trap
    gold_doc_ids: list[str] = field(default_factory=list)
    expected_facts: list[str] = field(default_factory=list)
    notes: str = ""


@dataclass
class CaseResult:
    id: str
    bucket: str
    question: str
    answer: str
    refused: bool
    refusal_type: str | None
    expected_refusal: str | None
    refusal_ok: bool | None
    retrieval_hit: bool | None
    citation_valid: bool | None
    support_score: float | None
    fact_hits: int | None
    fact_total: int | None
    top_score: float
    errors: list[str] = field(default_factory=list)


def load_questions(path: Path = QUESTIONS_PATH) -> list[QuestionCase]:
    cases: list[QuestionCase] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            cases.append(
                QuestionCase(
                    id=obj["id"],
                    question=obj["question"],
                    bucket=obj["bucket"],
                    gold_doc_ids=list(obj.get("gold_doc_ids") or []),
                    expected_facts=list(obj.get("expected_facts") or []),
                    notes=obj.get("notes") or "",
                )
            )
    return cases


def expected_refusal_for(bucket: str) -> str | None:
    if bucket in {"uncovered", "trap"}:
        return UNCOVERED_REFUSAL
    if bucket == "advice":
        return CLINICAL_ADVICE_REFUSAL
    return None


def evaluate_case(case: QuestionCase) -> CaseResult:
    result = ask(case.question)
    top = max((c.score for c in result.retrieved), default=0.0)
    errors: list[str] = []

    expected = expected_refusal_for(case.bucket)
    refusal_ok: bool | None = None
    if expected is not None:
        refusal_ok = result.answer.strip() == expected
        if not refusal_ok:
            errors.append(
                f"expected exact refusal for bucket={case.bucket}"
            )
    elif result.refused:
        # supported questions should answer
        refusal_ok = False
        errors.append("unexpected refusal on supported question")
    else:
        refusal_ok = True

    retrieval_hit: bool | None = None
    if case.gold_doc_ids:
        retrieved_ids = {c.doc_id for c in result.retrieved}
        retrieval_hit = bool(retrieved_ids & set(case.gold_doc_ids))
        if not retrieval_hit:
            errors.append("gold doc_id not in top-k retrieved")

    citation_valid: bool | None = None
    support_score: float | None = None
    fact_hits: int | None = None
    fact_total: int | None = None

    if not result.refused:
        allowed = {c.doc_id for c in result.retrieved}
        citation_valid, cite_errors = validate_citations(result.answer, allowed)
        errors.extend(cite_errors)

        texts = [c.text for c in result.retrieved]
        support_score, unsupported = sentences_with_support(result.answer, texts)
        if unsupported:
            errors.append(f"{len(unsupported)} sentence(s) weakly supported")

        if case.expected_facts:
            lower = result.answer.lower()
            fact_total = len(case.expected_facts)
            # "a|b" accepts either phrasing (e.g. "two days|2 days")
            fact_hits = sum(
                1
                for fact in case.expected_facts
                if any(alt.strip().lower() in lower for alt in fact.split("|"))
            )

    return CaseResult(
        id=case.id,
        bucket=case.bucket,
        question=case.question,
        answer=result.answer,
        refused=result.refused,
        refusal_type=result.refusal_type,
        expected_refusal=expected,
        refusal_ok=refusal_ok,
        retrieval_hit=retrieval_hit,
        citation_valid=citation_valid,
        support_score=support_score,
        fact_hits=fact_hits,
        fact_total=fact_total,
        top_score=top,
        errors=errors,
    )


def summarize(results: list[CaseResult]) -> dict:
    by_bucket = Counter(r.bucket for r in results)
    refusal_cases = [r for r in results if r.expected_refusal is not None]
    refusal_correct = [r for r in refusal_cases if r.refusal_ok]
    supported = [r for r in results if r.bucket == "supported"]
    answered = [r for r in supported if not r.refused]

    cite_ok = [r for r in answered if r.citation_valid]
    support_scores = [r.support_score for r in answered if r.support_score is not None]
    retrieval_checked = [r for r in supported if r.retrieval_hit is not None]
    retrieval_hits = [r for r in retrieval_checked if r.retrieval_hit]

    fact_pairs = [
        (r.fact_hits or 0, r.fact_total or 0)
        for r in answered
        if r.fact_total
    ]
    fact_hit_rate = (
        sum(h for h, t in fact_pairs) / sum(t for h, t in fact_pairs)
        if fact_pairs
        else None
    )

    return {
        "n_questions": len(results),
        "by_bucket": dict(by_bucket),
        "refusal_accuracy": (
            len(refusal_correct) / len(refusal_cases) if refusal_cases else None
        ),
        "refusal_correct": len(refusal_correct),
        "refusal_total": len(refusal_cases),
        "supported_answer_rate": (
            len(answered) / len(supported) if supported else None
        ),
        "citation_validity": (
            len(cite_ok) / len(answered) if answered else None
        ),
        "mean_support_score": (
            sum(support_scores) / len(support_scores) if support_scores else None
        ),
        "retrieval_hit_rate": (
            len(retrieval_hits) / len(retrieval_checked) if retrieval_checked else None
        ),
        "fact_hit_rate": fact_hit_rate,
        "settings": {
            "llm_model": get_settings().anthropic_model,
            "llm_effort": get_settings().anthropic_effort,
            "embedding_model": get_settings().embedding_model,
            "retrieval_threshold": get_settings().retrieval_threshold,
            "top_k": get_settings().top_k,
        },
    }


def render_markdown(summary: dict, results: list[CaseResult]) -> str:
    def pct(x: float | None) -> str:
        if x is None:
            return "n/a"
        return f"{100 * x:.1f}%"

    lines = [
        "# Evaluation results",
        "",
        "Generated by `grounded eval`. Refusal strings are exact-match.",
        "",
        "## Summary",
        "",
        f"- Questions: **{summary['n_questions']}**",
        f"- Buckets: `{summary['by_bucket']}`",
        f"- Refusal accuracy: **{pct(summary['refusal_accuracy'])}** "
        f"({summary['refusal_correct']}/{summary['refusal_total']})",
        f"- Supported answer rate: **{pct(summary['supported_answer_rate'])}**",
        f"- Citation validity (answered): **{pct(summary['citation_validity'])}**",
        f"- Mean lexical support score: **{pct(summary['mean_support_score'])}**",
        f"- Retrieval hit-rate @k (gold doc): **{pct(summary['retrieval_hit_rate'])}**",
        f"- Expected-fact hit-rate: **{pct(summary['fact_hit_rate'])}**",
        "",
        "### Settings",
        "",
        f"- Embedding: `{summary['settings']['embedding_model']}`",
        f"- LLM: `{summary['settings']['llm_model']}` "
        f"(effort `{summary['settings']['llm_effort']}`)",
        f"- Retrieval threshold: `{summary['settings']['retrieval_threshold']}`",
        f"- top_k: `{summary['settings']['top_k']}`",
        "",
        "## Per-question",
        "",
        "| id | bucket | refused | refusal_ok | retrieval_hit | cite_ok | support | notes |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        notes = "; ".join(r.errors) if r.errors else "ok"
        lines.append(
            "| {id} | {bucket} | {refused} | {rok} | {rh} | {cv} | {sup} | {notes} |".format(
                id=r.id,
                bucket=r.bucket,
                refused=r.refused,
                rok=r.refusal_ok,
                rh=r.retrieval_hit,
                cv=r.citation_valid,
                sup=("" if r.support_score is None else f"{r.support_score:.2f}"),
                notes=notes.replace("|", "/"),
            )
        )

    lines.extend(
        [
            "",
            "## Known limits",
            "",
            "- Lexical support is a proxy, not a medical entailment judge.",
            "- Retrieval threshold trades recall for safer refusals.",
            "- Generation depends on a hosted model (Claude); citations are required for non-refusals.",
            "- Corpus is general consumer medical knowledge (CDC/NIH PDFs), not guidelines for care.",
            "",
        ]
    )
    return "\n".join(lines)


def run_eval(
    questions_path: Path = QUESTIONS_PATH,
    out_md: Path = RESULTS_MD_PATH,
    out_json: Path = RESULTS_JSON_PATH,
) -> dict:
    cases = load_questions(questions_path)
    results = [evaluate_case(c) for c in cases]
    summary = summarize(results)
    payload = {
        "summary": summary,
        "results": [asdict(r) for r in results],
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    out_md.write_text(render_markdown(summary, results), encoding="utf-8")
    return summary