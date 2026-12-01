"""Harvest PDF links from public-domain agency publication catalogs.

Guessing PDF URLs breaks as agencies reorganise their sites (most guessed
NIH/NIDDK URLs now 404). Instead, crawl each catalog's own listing pages a
few links deep, collect the PDFs they link to, and verify each one starts
with %PDF before it enters data/manifest.json. Existing manifest entries are
kept. Run, then `grounded download`.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import deque
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "manifest.json"

LICENSE = "US government work — public domain"
USER_AGENT = "Mozilla/5.0 (compatible; grounded-assistant/0.1; educational assessment)"

# (agency, start url, path prefixes the crawl may follow, max depth, max pdfs)
SOURCES = [
    ("NIMH/NIH", "https://www.nimh.nih.gov/health/publications",
     ["/health/publications"], 2, 60),
    ("NCI/NIH", "https://www.cancer.gov/publications/patient-education",
     ["/publications/patient-education"], 2, 60),
    ("NHLBI/NIH", "https://www.nhlbi.nih.gov/resources",
     ["/resources", "/health-topics"], 1, 60),
]

HREF_RE = re.compile(r'href="([^"#]+)"', re.IGNORECASE)
# Skip non-English versions, promo material and institutional reports:
# they add near-duplicate or non-medical text to the index.
SKIP_RE = re.compile(r"spanish|espanol|español|-sp[._-]|_sp\.|chinese|korean|"
                     r"vietnamese|tagalog|depresion|entusiasmate|cuales-son|"
                     r"order-?form|poster|bookmark|flyer|coloring|activity-book|"
                     r"recipe|celebrating|constituency|report|action-plan|"
                     r"motivators|advancing-heart|get-excited|taking.care.of.our.hearts",
                     re.IGNORECASE)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def crawl(client: httpx.Client, start: str, prefixes: list[str], depth: int) -> list[str]:
    host = urlparse(start).netloc
    seen = {start}
    pdfs: list[str] = []
    queue = deque([(start, 0)])
    while queue:
        url, d = queue.popleft()
        try:
            resp = client.get(url, follow_redirects=True)
        except httpx.HTTPError:
            continue
        if resp.status_code != 200 or "html" not in resp.headers.get("content-type", ""):
            continue
        for href in HREF_RE.findall(resp.text):
            link = urldefrag(urljoin(str(resp.url), href)).url
            parsed = urlparse(link)
            if parsed.path.lower().endswith(".pdf"):
                if link not in pdfs and not SKIP_RE.search(link):
                    pdfs.append(link)
            elif (d < depth and parsed.netloc == host and link not in seen
                  and any(parsed.path.startswith(p) for p in prefixes)):
                seen.add(link)
                queue.append((link, d + 1))
    return pdfs


def is_pdf(client: httpx.Client, url: str) -> bool:
    try:
        with client.stream("GET", url, follow_redirects=True) as resp:
            if resp.status_code != 200:
                return False
            return next(resp.iter_bytes(8), b"").startswith(b"%PDF")
    except httpx.HTTPError:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else []
    known_urls = {m["url"] for m in manifest}
    known_ids = {m["id"] for m in manifest}

    headers = {"User-Agent": USER_AGENT}
    with httpx.Client(timeout=30.0, headers=headers) as client:
        for agency, start, prefixes, depth, cap in SOURCES:
            found = crawl(client, start, prefixes, depth)
            added = 0
            for url in found:
                if added >= cap or url in known_urls:
                    continue
                if not is_pdf(client, url):
                    continue
                stem = Path(urlparse(url).path).stem
                doc_id = f"{agency.split('/')[0].lower()}-{slugify(stem)}"
                if doc_id in known_ids:
                    continue
                manifest.append({
                    "id": doc_id,
                    "title": stem.replace("-", " ").replace("_", " ").strip(),
                    "url": url,
                    "agency": agency,
                    "license": LICENSE,
                    "topics": [],
                    "filename": f"{doc_id}.pdf",
                })
                known_urls.add(url)
                known_ids.add(doc_id)
                added += 1
            print(f"{agency}: {len(found)} PDF links found, {added} verified and added")

    print(f"Manifest size: {len(manifest)}")
    if not args.dry_run:
        MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n",
                            encoding="utf-8")


if __name__ == "__main__":
    main()
