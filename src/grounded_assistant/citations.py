"""Citation helpers: parse and validate sentence-level citations."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Citation form: [doc_id p.N]  e.g. [cdc-diabetes-basics p.2]
CITE_RE = re.compile(r"\[(?P<doc_id>[a-zA-Z0-9_-]+)\s+p\.(?P<page>\d+)\]")


@dataclass(frozen=True)
class Citation:
    doc_id: str
    page: int
    raw: str


def extract_citations(text: str) -> list[Citation]:
    out: list[Citation] = []
    for m in CITE_RE.finditer(text):
        out.append(
            Citation(
                doc_id=m.group("doc_id"),
                page=int(m.group("page")),
                raw=m.group(0),
            )
        )
    return out


def strip_citations(text: str) -> str:
    return CITE_RE.sub("", text).strip()


def citation_label(doc_id: str, page: int) -> str:
    return f"[{doc_id} p.{page}]"


def validate_citations(
    answer: str,
    allowed_doc_ids: set[str],
) -> tuple[bool, list[str]]:
    """Every citation must point to a retrieved document id."""
    cites = extract_citations(answer)
    if not cites:
        return False, ["no citations found in answer"]
    errors: list[str] = []
    for c in cites:
        if c.doc_id not in allowed_doc_ids:
            errors.append(f"citation {c.raw} not in retrieved set")
    return len(errors) == 0, errors


def sentences_with_support(
    answer: str,
    retrieved_texts: list[str],
    min_overlap_tokens: int = 3,
) -> tuple[float, list[str]]:
    """
    Lexical support check: fraction of non-refusal sentences that share
    enough content tokens with at least one retrieved chunk.
    """
    body = strip_citations(answer)
    # Split on sentence boundaries
    parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+", body) if s.strip()]
    if not parts:
        return 0.0, []

    retrieved_token_sets = [_tokens(t) for t in retrieved_texts]
    unsupported: list[str] = []
    supported = 0
    for sent in parts:
        st = _tokens(sent)
        if len(st) < 3:
            supported += 1
            continue
        ok = False
        for rt in retrieved_token_sets:
            if len(st & rt) >= min_overlap_tokens:
                ok = True
                break
        if ok:
            supported += 1
        else:
            unsupported.append(sent)
    return supported / len(parts), unsupported


def _tokens(text: str) -> set[str]:
    stop = {
        "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is",
        "are", "was", "were", "be", "as", "by", "with", "that", "this", "it",
        "from", "at", "can", "may", "not", "your", "you", "their", "they",
    }
    toks = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in toks if t not in stop and len(t) > 2}