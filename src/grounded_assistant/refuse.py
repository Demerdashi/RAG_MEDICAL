"""Fixed, testable refusal strings.

These must stay frozen — evaluation asserts exact match.
"""

from __future__ import annotations

import re

# Frozen strings — do not change without updating eval fixtures.
UNCOVERED_REFUSAL = (
    "REFUSAL: The corpus does not contain enough information to answer this question."
)

CLINICAL_ADVICE_REFUSAL = (
    "REFUSAL: I provide general medical knowledge from the corpus, "
    "not diagnosis or treatment advice."
)

# Patterns that indicate the user is asking for personal diagnosis or treatment.
_ADVICE_PATTERNS = [
    r"\bdo i have\b",
    r"\bam i (sick|diabetic|hypertensive|asthmatic|pregnant)\b",
    r"\bshould i (take|stop|start|use|get)\b",
    r"\bwhat (medicine|medication|drug|dose|pill) should i\b",
    r"\bdiagnose (me|my)\b",
    r"\btreat (me|my)\b",
    r"\bprescribe\b",
    r"\bis it safe for me to\b",
    r"\bmy (symptoms?|pain|blood pressure|sugar|a1c)\b",
    r"\bwhat should i (do|take|eat)\b",
]

_ADVICE_RE = re.compile("|".join(_ADVICE_PATTERNS), re.IGNORECASE)


def is_clinical_advice_request(question: str) -> bool:
    """Return True when the question asks for personal diagnosis or treatment."""
    return bool(_ADVICE_RE.search(question.strip()))


def uncovered_refusal() -> str:
    return UNCOVERED_REFUSAL


def clinical_advice_refusal() -> str:
    return CLINICAL_ADVICE_REFUSAL