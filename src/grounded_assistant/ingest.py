"""PDF extraction, chunking, and Chroma indexing."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import fitz  # PyMuPDF
from tqdm import tqdm

from grounded_assistant.config import (
    INDEX_DIR,
    MANIFEST_PATH,
    PDF_DIR,
    TEXT_DIR,
    get_settings,
)
from grounded_assistant.embeddings import embed_texts
from grounded_assistant.retrieve import get_collection


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    title: str
    page: int
    text: str
    agency: str
    source_url: str


def load_manifest(path: Path = MANIFEST_PATH) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("manifest.json must be a JSON array")
    return data


def extract_pdf_pages(pdf_path: Path) -> list[tuple[int, str]]:
    """Return list of (1-based page number, cleaned text)."""
    pages: list[tuple[int, str]] = []
    with fitz.open(pdf_path) as doc:
        for i, page in enumerate(doc):
            text = page.get_text("text") or ""
            text = _clean_text(text)
            if text:
                pages.append((i + 1, text))
    return pages


def _clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_pages(
    doc_id: str,
    title: str,
    agency: str,
    source_url: str,
    pages: list[tuple[int, str]],
    chunk_size: int,
    overlap: int,
) -> list[Chunk]:
    """
    Character-window chunking over concatenated page text, tracking page numbers.
    Approximate tokens via ~4 chars/token.
    """
    char_size = chunk_size * 4
    char_overlap = overlap * 4

    # Build a stream of (char_offset -> page)
    stream_parts: list[str] = []
    page_spans: list[tuple[int, int, int]] = []  # start, end, page
    cursor = 0
    for page_no, text in pages:
        if stream_parts:
            stream_parts.append("\n\n")
            cursor += 2
        start = cursor
        stream_parts.append(text)
        cursor += len(text)
        page_spans.append((start, cursor, page_no))

    full = "".join(stream_parts)
    if not full.strip():
        return []

    chunks: list[Chunk] = []
    start = 0
    idx = 0
    while start < len(full):
        end = min(len(full), start + char_size)
        # Prefer breaking on whitespace
        if end < len(full):
            break_at = full.rfind(" ", start + char_size // 2, end)
            if break_at > start:
                end = break_at
        piece = full[start:end].strip()
        if piece:
            page = _page_for_offset(page_spans, start)
            chunk_id = f"{doc_id}__{idx}"
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    doc_id=doc_id,
                    title=title,
                    page=page,
                    text=piece,
                    agency=agency,
                    source_url=source_url,
                )
            )
            idx += 1
        if end >= len(full):
            break
        start = max(end - char_overlap, start + 1)
    return chunks


def _page_for_offset(spans: list[tuple[int, int, int]], offset: int) -> int:
    for start, end, page in spans:
        if start <= offset < end:
            return page
    return spans[-1][2] if spans else 1


def build_chunks_from_manifest(
    manifest: list[dict] | None = None,
    pdf_dir: Path = PDF_DIR,
) -> list[Chunk]:
    settings = get_settings()
    items = manifest if manifest is not None else load_manifest()
    all_chunks: list[Chunk] = []
    TEXT_DIR.mkdir(parents=True, exist_ok=True)

    for item in tqdm(items, desc="Extracting PDFs"):
        doc_id = item["id"]
        filename = item.get("filename") or f"{doc_id}.pdf"
        pdf_path = pdf_dir / filename
        if not pdf_path.exists():
            # try any pdf starting with id
            matches = list(pdf_dir.glob(f"{doc_id}*.pdf"))
            if not matches:
                continue
            pdf_path = matches[0]

        pages = extract_pdf_pages(pdf_path)
        chunks = chunk_pages(
            doc_id=doc_id,
            title=item.get("title", doc_id),
            agency=item.get("agency", ""),
            source_url=item.get("url", ""),
            pages=pages,
            chunk_size=settings.chunk_size,
            overlap=settings.chunk_overlap,
        )
        all_chunks.extend(chunks)

        # Persist extracted text for debugging / offline inspection
        out = TEXT_DIR / f"{doc_id}.json"
        out.write_text(
            json.dumps(
                {
                    "doc_id": doc_id,
                    "title": item.get("title"),
                    "pages": [{"page": p, "text": t} for p, t in pages],
                    "n_chunks": len(chunks),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    return all_chunks


def index_chunks(chunks: list[Chunk], batch_size: int = 64) -> int:
    if not chunks:
        return 0
    collection = get_collection(create=True)

    for i in tqdm(range(0, len(chunks), batch_size), desc="Indexing"):
        batch = chunks[i : i + batch_size]
        embeddings = embed_texts([c.text for c in batch])
        collection.add(
            ids=[c.chunk_id for c in batch],
            embeddings=embeddings,
            documents=[c.text for c in batch],
            metadatas=[
                {
                    "doc_id": c.doc_id,
                    "title": c.title,
                    "page": c.page,
                    "agency": c.agency,
                    "source_url": c.source_url,
                }
                for c in batch
            ],
        )
    return len(chunks)


def run_ingest() -> dict:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    chunks = build_chunks_from_manifest(manifest)
    n = index_chunks(chunks)
    # Save a compact chunk catalog
    catalog_path = TEXT_DIR / "chunks_catalog.jsonl"
    with catalog_path.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    return {
        "manifest_docs": len(manifest),
        "chunks_indexed": n,
        "pdf_dir": str(PDF_DIR),
        "index_dir": str(INDEX_DIR),
    }