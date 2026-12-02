"""CLI: download, ingest, ask, eval."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel

from grounded_assistant.config import MANIFEST_PATH, PDF_DIR, ROOT, get_settings
from grounded_assistant.generate import ask, format_answer_for_cli, result_to_dict
from grounded_assistant.ingest import run_ingest
from grounded_assistant.evaluate import run_eval

app = typer.Typer(
    name="grounded",
    help="Grounded medical-knowledge assistant (citations + fixed refusals).",
    add_completion=False,
)
console = Console()


@app.command("download")
def download_cmd(
    limit: Optional[int] = typer.Option(
        None, help="Download only the first N manifest entries (smoke test)."
    ),
    force: bool = typer.Option(False, help="Re-download even if file exists."),
) -> None:
    """Download PDFs listed in data/manifest.json."""
    script = ROOT / "scripts" / "download_corpus.py"
    cmd = [sys.executable, str(script)]
    if limit is not None:
        cmd.extend(["--limit", str(limit)])
    if force:
        cmd.append("--force")
    raise typer.Exit(subprocess.call(cmd))


@app.command("ingest")
def ingest_cmd() -> None:
    """Extract, chunk, embed, and index downloaded PDFs into Chroma."""
    console.print("[bold]Ingesting corpus…[/bold]")
    stats = run_ingest()
    console.print(Panel.fit(json.dumps(stats, indent=2), title="Ingest complete"))


@app.command("ask")
def ask_cmd(
    question: str = typer.Argument(..., help="User question"),
    json_out: bool = typer.Option(False, "--json", help="Print machine-readable JSON"),
) -> None:
    """Answer a question from the corpus with citations, or refuse."""
    try:
        result = ask(question)
    except RuntimeError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    if json_out:
        console.print_json(data=result_to_dict(result))
    else:
        console.print(format_answer_for_cli(result))


@app.command("chat")
def chat_cmd(
    port: int = typer.Option(8501, help="Port for the web UI."),
) -> None:
    """Open the chat web UI (Streamlit)."""
    app_path = Path(__file__).with_name("app.py")
    cmd = [
        sys.executable, "-m", "streamlit", "run", str(app_path),
        "--server.port", str(port),
        "--browser.gatherUsageStats", "false",
    ]
    raise typer.Exit(subprocess.call(cmd))


@app.command("eval")
def eval_cmd() -> None:
    """Run the evaluation suite and write eval/results.md."""
    console.print("[bold]Running evaluation…[/bold]")
    try:
        summary = run_eval()
    except RuntimeError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    console.print(Panel.fit(json.dumps(summary, indent=2), title="Eval summary"))
    console.print("Wrote eval/results.md and eval/results.json")


@app.command("info")
def info_cmd() -> None:
    """Show config and data paths."""
    s = get_settings()
    console.print(
        {
            "root": str(ROOT),
            "manifest": str(MANIFEST_PATH),
            "pdf_dir": str(PDF_DIR),
            "embedding_model": s.embedding_model,
            "llm_model": s.anthropic_model,
            "llm_effort": s.anthropic_effort,
            "anthropic_api_key_in_env_file": bool(
                s.anthropic_api_key and s.anthropic_api_key.get_secret_value()
            ),
            "retrieval_threshold": s.retrieval_threshold,
            "top_k": s.top_k,
        }
    )


def main() -> None:
    app()


if __name__ == "__main__":
    main()