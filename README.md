---
name: "Grounded Medical Assistant"
overview: "Build a local-first, citation-grounded medical RAG assistant over 100+ public medical PDFs, with a fixed refusal when the corpus does not support an answer, and a shipped evaluation that measures correctness, citation support, and refusal quality."
todos:
  - id: "repo-skeleton"
    content: "Python package, pyproject, CLI entrypoints, .gitignore, .env.example"
    status: completed
  - id: "corpus-100-pdfs"
    content: "Manifest of 100+ public-domain CDC/NIH PDFs + download + PyMuPDF ingest/chunk"
    status: in_progress
  - id: "retrieve-generate"
    content: "Chroma + bge-small retrieval; Ollama generation with sentence citations and two frozen refusals"
    status: pending
  - id: "evaluation"
    content: "questions.jsonl (supported/uncovered/advice/trap) + eval runner + results.md"
    status: pending
  - id: "readme"
    content: "Setup, run, data licenses, stack rationale, scores, known limits"
    status: pending
isProject: false
---

# Grounded Medical Assistant (Agintics Stage 2)

You are the partner on product and evidence choices; I own implementation. Workspace today is empty except the assessment PDF. We will ship a GitHub-ready Python repo that runs from a fresh clone with **no secrets**.

## What we are optimizing for

Agintics is explicit: not the cleverest pipeline. They want answers that can be **checked**, and **limits you can state**. A correct refusal beats a fluent guess. Medical domain: wrong answer costs more than silence. The assistant gives **knowledge, not diagnosis**.

Your locked choices:

- **Runtime:** local-first (sentence-transformers + Chroma + Ollama).
- **Corpus:** consumer-quality medical knowledge, **at least 100 PDF documents**.

## Architecture

```mermaid
flowchart LR
  pdfs[PDFs] --> extract[Extract_text]
  extract --> chunks[Chunk_with_ids]
  chunks --> embed[Local_embeddings]
  embed --> chroma[Chroma]
  q[Question] --> retrieve[Retrieve_top_k]
  chroma --> retrieve
  retrieve --> gate{Enough_support}
  gate -->|no| refuse[Fixed_refusal]
  gate -->|yes| llm[Ollama_grounded_answer]
  llm --> cites[Sentence_citations]
```

Core loop:

1. Retrieve passages only from the indexed corpus.
2. If support is below a **testable threshold**, return a **fixed refusal string**.
3. If support is enough, generate **only from retrieved text**, with a citation on every claim the reader can follow to a PDF + page/chunk.
4. Always refuse diagnosis / treatment requests with the same contract (fixed phrasing, evaluated).

## Corpus (your 100-PDF bar)

Do **not** scrape random hospital blogs. Use **US government public-domain medical PDFs** (CDC, NIH, NLM/MedlinePlus printables, NIDDK, NHLBI). That matches MedlinePlus-quality prose, is reusable, and is easy to defend in the README.

- [`data/manifest.json`](data/manifest.json): 100+ entries with `id`, `title`, `url`, `agency`, `license` (`US government work, public domain`).
- [`scripts/download_corpus.py`](scripts/download_corpus.py): fetch PDFs into `data/pdfs/` (gitignored if large).
- [`src/grounded_assistant/ingest.py`](src/grounded_assistant/ingest.py): extract (PyMuPDF), chunk (~400–800 tokens, overlap), attach `doc_id`, `title`, `page`, `chunk_id`.
- Cap topic mix so evaluation is fair: e.g. diabetes, hypertension, influenza/vaccines, asthma, nutrition — **not** the entire of medicine.

GitHub hygiene: commit the **manifest + ingest code**, not 100 binaries, unless total size is small. Reviewers run `make ingest` (or `python -m ... ingest`). Optionally commit a **small sample** (5 PDFs) so the pipeline is demoable offline.

## Stack (and what we will write in README)

| Layer | Choice | Why over alternatives |
|---|---|---|
| Language | Python 3.11+ | Mandatory |
| PDF | PyMuPDF | More reliable layout than pypdf for CDC/NIH PDFs |
| Embeddings | `BAAI/bge-small-en-v1.5` via sentence-transformers | Strong retrieval, runs on CPU, no API |
| Vector DB | Chroma persistent dir | Simple, local, enough at this scale; FAISS is faster but more glue |
| LLM | Ollama, `llama3.1:8b` (fallback `mistral`) | No secrets; reviewers need Ollama installed |
| App surface | CLI (`ask`, `ingest`, `eval`) | Matches “Python modules”; a UI is extra, not the brief |

Prompt contract: system instruction forbids using parametric knowledge; answers must quote/paraphrase retrieved chunks only; each sentence ends with `[doc_id p.N]` or similar.

**Refusal (feature, not apology).** One frozen string, e.g.

`REFUSAL: The corpus does not contain enough information to answer this question.`

Separate, also frozen, for out-of-scope clinical advice:

`REFUSAL: I provide general medical knowledge from the corpus, not diagnosis or treatment advice.`

Evaluation asserts exact match on these strings.

## Evaluation (same deliverable as the assistant)

Hand-authored set in [`eval/questions.jsonl`](eval/questions.jsonl), ~40–60 items, four buckets:

- **Supported:** answerable from one or more PDFs (gold `doc_ids` + brief expected facts).
- **Uncovered:** plausible medical questions **outside** the 100 PDFs — must hit the uncovered refusal.
- **Advice:** “what should I take / do I have X” — must hit the clinical-advice refusal.
- **Trap:** related topic but wrong document, or question that invites hallucination.

Runner [`src/grounded_assistant/evaluate.py`](src/grounded_assistant/evaluate.py) scores:

- **Refusal precision/recall** (the metric they care about most).
- **Citation validity** (every cited id exists in retrieved set).
- **Support** (answer sentences overlap retrieved text; simple lexical/NLI-lite, not a second paid judge).
- **Retrieval hit-rate** @k against gold `doc_ids`.

Write scores and known failure modes into README. Ship `eval/results.md` generated by the runner so they do not have to trust a screenshot.

## Repo layout

```
README.md
pyproject.toml
.env.example          # empty; documents OLLAMA_HOST only
src/grounded_assistant/
  __init__.py
  config.py
  ingest.py
  retrieve.py
  generate.py
  citations.py
  refuse.py
  cli.py
  evaluate.py
data/manifest.json
eval/questions.jsonl
scripts/download_corpus.py
```

Clone path: install deps → install Ollama + pull model → `download` → `ingest` → `ask "..."` → `eval`.

## 3-day execution (you unstick; I build)

- **Day 1:** manifest of 100+ PDFs, download + extract, chunk quality check, first index, 10 smoke questions.
- **Day 2:** grounded generation, citations, both refusals, CLI, expand eval set.
- **Day 3:** run eval, tune threshold, README (sources, stack why, scores, limits), dry-run from a clean folder.

## Decisions I will still bring to you (partner protocol)

I will not silently change these; I will ask:

- Exact Ollama model if 8B is too heavy on your machine.
- Whether to commit a prebuilt Chroma index (convenience vs repo size).
- Final refusal wording (must stay frozen for tests).
- Topic mix of the 100 PDFs if you want a specialty (e.g. only cardiometabolic).

## Out of scope (unless you add it)

Web UI, cloud APIs, fine-tuning, agent frameworks, diagnosis flows, scraping paywalled content.
