"""Download PDFs from data/manifest.json into data/pdfs/."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "manifest.json"
PDF_DIR = ROOT / "data" / "pdfs"
REPORT = ROOT / "data" / "download_report.json"

USER_AGENT = (
    "grounded-assistant/0.1 (+https://github.com/; educational assessment; "
    "respectful bulk download of public US government PDFs)"
)


def is_pdf_bytes(data: bytes) -> bool:
    return data[:5] == b"%PDF-"


def download_one(
    client: httpx.Client,
    item: dict,
    force: bool = False,
) -> dict:
    filename = item.get("filename") or f"{item['id']}.pdf"
    dest = PDF_DIR / filename
    result = {
        "id": item["id"],
        "url": item["url"],
        "filename": filename,
        "status": "skipped",
        "bytes": 0,
        "error": None,
    }
    if dest.exists() and dest.stat().st_size > 1000 and not force:
        result["status"] = "exists"
        result["bytes"] = dest.stat().st_size
        return result

    try:
        resp = client.get(item["url"], follow_redirects=True)
        if resp.status_code != 200:
            result["status"] = "http_error"
            result["error"] = f"HTTP {resp.status_code}"
            return result
        content_type = (resp.headers.get("content-type") or "").lower()
        data = resp.content
        if not is_pdf_bytes(data):
            # Some servers mislabel; still reject HTML
            if b"<html" in data[:500].lower() or "text/html" in content_type:
                result["status"] = "not_pdf"
                result["error"] = f"content-type={content_type}"
                return result
            if not is_pdf_bytes(data):
                result["status"] = "not_pdf"
                result["error"] = "missing %PDF- magic"
                return result
        dest.write_bytes(data)
        result["status"] = "downloaded"
        result["bytes"] = len(data)
    except Exception as exc:  # noqa: BLE001 - collect per-file errors
        result["status"] = "exception"
        result["error"] = str(exc)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Download medical PDF corpus")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    if not MANIFEST.exists():
        print(f"Missing {MANIFEST}. Run scripts/build_manifest.py first.", file=sys.stderr)
        return 1

    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if args.limit is not None:
        items = items[: args.limit]

    PDF_DIR.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []
    headers = {"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"}

    with httpx.Client(timeout=60.0, headers=headers) as client:
        for item in tqdm(items, desc="Downloading PDFs"):
            results.append(download_one(client, item, force=args.force))

    ok_statuses = {"downloaded", "exists"}
    ok = [r for r in results if r["status"] in ok_statuses]
    failed = [r for r in results if r["status"] not in ok_statuses]

    report = {
        "total": len(results),
        "ok": len(ok),
        "failed": len(failed),
        "results": results,
    }
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"OK: {len(ok)} / {len(results)}")
    if failed:
        print("Failures:")
        for r in failed[:30]:
            print(f"  - {r['id']}: {r['status']} {r.get('error')}")
        if len(failed) > 30:
            print(f"  … and {len(failed) - 30} more (see data/download_report.json)")

    # Assessment requires >= 100 PDFs
    if len(ok) < 100:
        print(
            f"WARNING: only {len(ok)} PDFs available; need >= 100. "
            "Update manifest URLs and re-run.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())