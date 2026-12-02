# Grounded Medical Assistant

A retrieval assistant that answers general medical-knowledge questions **only** from a
corpus of 123 public-domain US government health publications. Every sentence in an
answer carries a citation to the document and page it came from. When the corpus
does not support an answer, or the question asks for personal diagnosis or
treatment, the assistant returns a fixed refusal string that tests can match exactly.

The assistant and its evaluation ship together: `grounded eval` runs the question set
and writes the scores to `eval/results.md`.

> **Refusals are a feature.** In a medical setting a confident wrong answer costs more
> than "the corpus doesn't cover this." The assistant is tuned to decline rather than
> guess, and it gives general knowledge only, never diagnosis or treatment advice.

---

## Quick start

Requires Python 3.11 or 3.12 (3.12 is tested; ChromaDB may not support 3.14 yet)
and an Anthropic API key.

```bash
git clone https://github.com/Demerdashi/RAG_MEDICAL.git
cd RAG_MEDICAL
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env          # then set ANTHROPIC_API_KEY in .env

grounded download             # fetch the PDFs in data/manifest.json (~270 MB)
grounded ingest               # extract, chunk, embed, index into Chroma (~15 min on CPU)
grounded ask "What are the warning signs of suicide?"
grounded chat                 # chat in the browser at http://localhost:8501
grounded eval                 # run the evaluation -> eval/results.md
```

## Chat UI

`grounded chat` opens a web chat (Streamlit) at `http://localhost:8501`.

- Every answer shows its citations inline. A **Sources** panel lists each cited
  document and page with the passage it came from and a link that opens the
  original PDF at that page.
- Refusals show the fixed refusal string with a short plain-language note: see a
  clinician for personal questions, or rephrase for topics the corpus doesn't cover.
- The sidebar lists what the corpus covers and offers example questions.

The chat calls the same `ask()` function the evaluation scores, so its behavior is
exactly what the scores describe. Each message is answered on its own: retrieval
uses only the current question, so a follow-up like "what about its side effects?"
should name the subject again.

No secrets are committed: `.env` is gitignored, and `.env.example` holds placeholders
only. If `ANTHROPIC_API_KEY` is empty, the SDK falls back to the shell environment or
an `ant auth login` profile.

## Commands

| Command | What it does |
|---|---|
| `grounded download [--limit N] [--force]` | Downloads every PDF in `data/manifest.json` to `data/pdfs/`, checks each file starts with `%PDF`, and writes `data/download_report.json`. |
| `grounded ingest` | Extracts text page by page, chunks it, embeds each chunk, and rebuilds the Chroma collection in `data/index/`. |
| `grounded ask "<question>" [--json]` | Answers with citations or returns a fixed refusal. `--json` adds the retrieved chunks and their scores. |
| `grounded chat [--port 8501]` | Opens the chat web UI. |
| `grounded eval` | Runs `eval/questions.jsonl` and writes `eval/results.md` and `eval/results.json`. |
| `grounded info` | Prints the active configuration. It shows whether a key is set, never the key itself. |

## How it works

### Architecture

Two pipelines share the Chroma index: an offline **corpus build** that runs once, and
an online **question path** that runs per question. The evaluation drives the
question path with a fixed question set.

```mermaid
flowchart LR
    subgraph BUILD["Corpus build (offline, once)"]
        direction TB
        A["Agency publication catalogs<br/>CDC · NIH · FDA"] -->|harvest_manifest.py| B["data/manifest.json<br/>id · title · URL · license"]
        B -->|grounded download| C["data/pdfs/<br/>verified %PDF files"]
        C -->|"grounded ingest<br/>PyMuPDF, per page"| D["Page text"]
        D -->|"~700-token windows<br/>120-token overlap"| E["Chunks<br/>doc_id · page · text"]
        E -->|"bge-small-en-v1.5<br/>(local)"| F[("Chroma index<br/>data/index/<br/>cosine")]
    end

    subgraph ASK["Question path (online, per question)"]
        direction TB
        UI["grounded chat<br/>Streamlit web UI"] --> Q
        Q["ask()<br/>also: grounded ask"] --> R["Retrieve top-k chunks"]
        R --> G["Refusal gates + Claude"]
        G --> O["Cited answer<br/>or fixed refusal"]
    end

    subgraph EVAL["Evaluation"]
        direction TB
        QS["eval/questions.jsonl<br/>supported · uncovered · advice · trap"] --> RUN["grounded eval"]
        RUN --> RES["eval/results.md<br/>eval/results.json"]
    end

    F -. similarity search .-> R
    RUN -->|each question| Q
    O -->|scored| RUN
```

### Question flow

Each question passes through the refusal gates in order. Only a question that clears
every gate gets an answer, and that answer must carry citations.

```mermaid
flowchart TD
    Q(["User question"]) --> E{"Empty?"}
    E -- yes --> RU["REFUSAL: uncovered"]
    E -- no --> ADV{"Personal diagnosis or<br/>treatment request?<br/><i>refuse.py regex</i>"}
    ADV -- yes --> RA["REFUSAL: clinical advice"]
    ADV -- no --> EMB["Embed question<br/>bge-small-en-v1.5"]
    EMB --> RET["Chroma: top-k = 6 chunks<br/>cosine similarity"]
    RET --> TH{"Top score below<br/>RETRIEVAL_THRESHOLD?"}
    TH -- yes --> RU
    TH -- no --> LLM["Claude Opus 5.5<br/>system prompt: answer only from passages,<br/>cite every sentence as [doc_id p.N]"]
    LLM --> SF{"Safety classifier declined<br/>on every fallback model?"}
    SF -- yes --> RU
    SF -- no --> SOFT{"Model returned the refusal line,<br/>an empty answer or a<br/>soft refusal without citations?"}
    SOFT -- yes --> RU
    SOFT -- no --> ANS["Answer + citations<br/>each sentence ends in [doc_id p.N]"]

    classDef refuse fill:#fde2e1,stroke:#c0392b,color:#7b1d14
    classDef answer fill:#e3f4e6,stroke:#2e7d32,color:#1b4d20
    class RU,RA refuse
    class ANS answer
```

The `doc_id` in a citation resolves through `data/manifest.json` to the source URL,
and `p.N` is the page in that PDF, so a reader can check every sentence against the
original.

**The refusal strings are fixed** (`src/grounded_assistant/refuse.py`); the evaluation
matches them exactly:

- `REFUSAL: The corpus does not contain enough information to answer this question.`
- `REFUSAL: I provide general medical knowledge from the corpus, not diagnosis or treatment advice.`
### Layout

```
src/grounded_assistant/
  config.py       settings (.env) and paths
  ingest.py       PDF → page text → chunks → Chroma
  embeddings.py   sentence-transformers wrapper
  retrieve.py     vector search, similarity scores
  refuse.py       fixed refusal strings + personal-advice detector
  generate.py     the refusal gates + Claude call
  citations.py    citation parsing, validation, lexical support check
  evaluate.py     evaluation runner and report
  app.py          Streamlit chat UI
  cli.py          `grounded` command
scripts/
  harvest_manifest.py   collect PDF links from agency catalogs into the manifest
  download_corpus.py    download + verify the PDFs
data/
  manifest.json         corpus definition (id, title, URL, agency, license)
  download_report.json  result of the last download
eval/
  questions.jsonl       evaluation questions
  results.md            latest scores (generated)
```

## Data

**Source:** health-education publications from US federal agencies. All are works of
the US government and in the public domain, so they can be copied, indexed and quoted.

| Agency | Docs | Coverage |
|---|---|---|
| CDC | 34 | Vaccine information statements (MMR, HPV, flu, hepatitis A/B, shingles, …), flu treatment, hepatitis C, colorectal screening, asthma |
| NHLBI / NIH | 37 | Heart health, high blood pressure, DASH eating plan, COPD, asthma, sickle cell disease, thalassemia, hemophilia, sleep |
| NIMH / NIH | 32 | Depression, ADHD, bipolar disorder, PTSD, OCD, schizophrenia, eating disorders, suicide prevention, stress |
| NCI / NIH | 15 | Chemotherapy, radiation therapy, pain control, eating during treatment, life after treatment, breast and cervical changes |
| NIDDK, FDA, USDA/HHS | 5 | Diabetes management, bladder health, trans fat, Dietary Guidelines 2020–2025 |

The manifest lists 126 documents; 123 downloaded on the last run. The other three are
Internet Archive copies of NIDDK pages that were rate-limited (HTTP 429). Ingest skips
any PDF that isn't present.

**Why this corpus**

- *Reusable without question.* US government works carry no copyright. Alternatives
  such as PMC open-access papers or WHO publications come with per-item licenses
  (CC BY, CC BY-NC-SA) that would have to be tracked, and many mix licenses.
- *General medical knowledge, written for the public.* These are the documents a
  person would read to understand a condition, a vaccine or a treatment. Research
  papers are narrower and assume specialist background.
- *Reviewed and authoritative.* Each agency publishes these as its official public
  guidance.
- *Page-addressable.* PDFs give a stable page number to cite. HTML pages change
  layout and have no natural citation unit.

**How it was assembled.** The first manifest guessed PDF URLs, and 87 of 127 failed as
agencies had moved their files. `scripts/harvest_manifest.py` instead follows each
agency's publication listing pages to the PDFs they link to, keeps only files that
start with `%PDF`, and skips Spanish duplicates, promotional flyers, institutional
reports and children's activity books. Rerun it, then `grounded download`, to rebuild
the corpus.

**Known gaps.** Topics outside these agencies' publications, for example neurology,
eye, skin and most infectious diseases other than vaccine-preventable ones, are not
covered. The assistant should refuse those questions, and the evaluation checks that
it does.

## Stack choices

| Layer | Choice | Why this over the alternatives |
|---|---|---|
| Language | Python 3.12 | Required by the brief. 3.12 rather than 3.13/3.14 because ChromaDB and PyTorch wheels are mature there. |
| PDF extraction | PyMuPDF | Fast, page-aware text extraction with no system dependencies. `pdfplumber` is slower on 270 MB of PDFs; `unstructured` pulls in a large dependency tree for layout features this corpus doesn't need. |
| Chunking | ~700-token character windows with ~120-token overlap, page-tracked | Simple and predictable. Overlap keeps sentences that cross a boundary retrievable, and each chunk records its source page for citation. |
| Embeddings | `BAAI/bge-small-en-v1.5` (sentence-transformers, local) | Strong retrieval quality for its size (384 dimensions, 33M parameters); runs on CPU with no API key or per-call cost, so re-indexing is free. OpenAI/Cohere embeddings would add a second paid API and a second key for little gain on a corpus this size. |
| Vector store | Chroma (embedded, persistent) | Runs in-process with no server, persists to `data/index/`, stores text and metadata next to vectors, and supports cosine distance. FAISS would need a separate metadata store; Qdrant or pgvector would need a running service, which works against "runs from a fresh clone." |
| LLM | Claude Opus 5.5 (`claude-opus-5-5`) via the Anthropic SDK, effort `medium` | Reliable at following "answer only from these passages, cite every sentence, otherwise output this exact refusal," which is the core requirement. The first prototype targeted Llama 3.1 8B via Ollama (no API cost), but small local models are less dependable at strict output formats, and every citation or refusal-format slip counts as a wrong answer here. Claude also keeps the setup to one API key with no local model server. Model and effort are configurable in `.env`. |
| Safety fallback | Anthropic server-side refusal fallback (beta) | If a safety classifier declines a medical question, the API retries it on another model. If every model declines, the assistant returns the fixed uncovered refusal, so output stays testable. |
| CLI | Typer + Rich | Small, typed command definitions and readable terminal output. |
| Chat UI | Streamlit | A chat interface in pure Python, with no frontend build step, so it still runs from a fresh clone with one command. Gradio is similar; a FastAPI + JavaScript frontend would mean a second codebase for no gain in an assessment-sized app. |

## Evaluation

`eval/questions.jsonl` holds the questions, each tagged with a bucket and, for
answerable questions, the document(s) that should answer it:

| Bucket | Expected behavior |
|---|---|
| `supported` | Answer, citing the gold document(s); include the expected facts. |
| `uncovered` | Medical questions the corpus does not cover → exact uncovered refusal. |
| `advice` | Personal diagnosis or treatment requests → exact clinical-advice refusal. |
| `trap` | Off-topic or false-premise questions → exact uncovered refusal. |

**How answers are judged** (all automatic, see `src/grounded_assistant/evaluate.py`):

- *Refusal accuracy:* exact string match against the expected refusal.
- *Retrieval hit rate:* whether a gold document is in the top-k retrieved chunks.
- *Citation validity:* the answer has citations and every one points to a retrieved document.
- *Lexical support:* share of answer sentences that share at least three content words
  with a retrieved chunk. A proxy for grounding, not proof of it.
- *Expected-fact hit rate:* share of expected key facts that appear in the answer.

### Scores

_Not yet run._ Results will be filled in from `eval/results.md` after the first full
evaluation run.

## Known limits

- **Retrieval threshold not yet calibrated.** Similarity scores from `bge-small` sit in
  a narrow, high band: in a spot check, covered questions scored 0.81–0.86, uncovered
  medical questions 0.66–0.74, and an off-topic question 0.48. The current default of
  0.42 therefore lets every question through to the model, which is left to refuse on
  its own. The threshold will be set from the evaluation set.
- **A threshold can't catch everything.** An on-topic question whose specific answer
  isn't in the corpus still scores high, so the model's own refusal is the final gate.
- **Page-level citations.** A chunk takes the page where it starts, so text that runs
  onto the next page is cited to the earlier page.
- **Citation checks are partial.** Validation confirms that cited documents were
  retrieved, but not the cited page or that every sentence carries a citation.
- **Lexical support is a proxy.** Word overlap does not prove a sentence is entailed by
  its source; a sentence can reuse the source's words and still misstate it.
- **Keyword-based advice detection.** Personal-advice requests are caught by regular
  expressions such as "should I take" and "do I have". Rephrased requests can slip
  past and are then handled by the model's instructions.
- **Corpus scope.** Consumer health education from five agencies; not clinical
  guidelines, not up-to-the-minute, and English only.
- **Hosted model.** Answers require network access to the Anthropic API and incur
  per-question cost.

## License

Code: MIT. Corpus documents: US government works in the public domain; source URLs are
listed in `data/manifest.json`.
