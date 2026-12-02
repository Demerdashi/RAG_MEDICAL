"""Streamlit chat UI over the same `ask()` pipeline the evaluation scores.

Run with `grounded chat` (or `streamlit run src/grounded_assistant/app.py`).
Each message is answered independently: retrieval uses only the current
question, so follow-ups must be self-contained.
"""

from __future__ import annotations

import json
from functools import lru_cache

import streamlit as st

from grounded_assistant.citations import extract_citations
from grounded_assistant.config import MANIFEST_PATH, get_settings
from grounded_assistant.generate import AnswerResult, ask
from grounded_assistant.retrieve import get_collection

EXAMPLES = [
    "What are the warning signs of suicide?",
    "What reactions can happen after MMR vaccination?",
    "What is the DASH eating plan?",
    "When do flu antiviral drugs work best?",
]

REFUSAL_NOTES = {
    "clinical_advice": (
        "This assistant shares general medical knowledge from public health "
        "publications. For questions about your own health, please talk to a "
        "doctor, nurse or pharmacist."
    ),
    "uncovered": (
        "The documents this assistant can read don't cover this question, so it "
        "declines rather than guess. Try rephrasing, or ask about a topic listed "
        "in the sidebar."
    ),
    "model_refusal": (
        "The model declined to answer this question, so the assistant returns "
        "its standard refusal."
    ),
}


@lru_cache(maxsize=1)
def load_manifest() -> dict[str, dict]:
    items = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {item["id"]: item for item in items}


@st.cache_resource
def index_size() -> int:
    return get_collection(create=False).count()


def render_sources(result: AnswerResult) -> None:
    """List each cited (doc, page) once, linking to the source PDF at that page."""
    manifest = load_manifest()
    cited = []
    for c in extract_citations(result.answer):
        if (c.doc_id, c.page) not in cited:
            cited.append((c.doc_id, c.page))
    if not cited:
        return
    with st.expander(f"Sources ({len(cited)})"):
        for doc_id, page in cited:
            item = manifest.get(doc_id, {})
            title = item.get("title", doc_id)
            agency = item.get("agency", "")
            url = item.get("url")
            label = f"**[{doc_id} p.{page}]** {title}"
            if agency:
                label += f" · {agency}"
            if url:
                label += f" · [open PDF at page {page}]({url}#page={page})"
            st.markdown(label)
            passage = next(
                (r.text for r in result.retrieved if r.doc_id == doc_id and r.page == page),
                None,
            )
            if passage:
                st.caption(passage[:600] + ("…" if len(passage) > 600 else ""))


def render_result(result: AnswerResult) -> None:
    if result.refused:
        st.markdown(f"`{result.answer}`")
        st.info(REFUSAL_NOTES.get(result.refusal_type or "uncovered", ""))
    else:
        st.markdown(result.answer)
        render_sources(result)


def sidebar() -> None:
    settings = get_settings()
    with st.sidebar:
        st.header("About")
        st.write(
            "Answers come only from public-domain health publications by the "
            "CDC, NIH (NHLBI, NIMH, NCI, NIDDK) and FDA. Every sentence cites "
            "the document and page it came from."
        )
        st.write(
            "**Covered:** vaccines, mental health, heart and lung health, blood "
            "disorders, cancer treatment, diabetes, nutrition, sleep."
        )
        st.caption(
            f"{len(load_manifest())} documents · {index_size()} indexed chunks · "
            f"{settings.anthropic_model}"
        )
        st.header("Try asking")
        for q in EXAMPLES:
            if st.button(q, use_container_width=True):
                st.session_state.pending = q
        if st.button("Clear chat", type="secondary"):
            st.session_state.history = []


def main() -> None:
    st.set_page_config(page_title="Grounded Medical Assistant", page_icon="🩺")
    st.title("Grounded Medical Assistant")
    st.caption(
        "General medical knowledge with citations. Not a substitute for "
        "professional diagnosis or treatment."
    )

    st.session_state.setdefault("history", [])
    sidebar()

    if index_size() == 0:
        st.error("The index is empty. Run `grounded download` and `grounded ingest` first.")
        st.stop()

    for question, result in st.session_state.history:
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            render_result(result)

    question = st.chat_input("Ask a medical question…") or st.session_state.pop("pending", None)
    if not question:
        return

    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Searching the corpus…"):
            try:
                result = ask(question)
            except RuntimeError as exc:
                st.error(str(exc))
                return
        render_result(result)
    st.session_state.history.append((question, result))


main()
