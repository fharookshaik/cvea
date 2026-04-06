from __future__ import annotations

import asyncio
import os
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel

from cvea import __version__
from cvea.config import load_config
from cvea.report import generate_report

app = typer.Typer(
    name="cvea",
    help="CVEA - Detect vulnerabilities, get fixes, test in sandbox, generate reports",
    add_completion=False,
)
console = Console()


@app.command()
def main(
    repo_path: str = typer.Argument(..., help="Path to the repository to scan"),
    format: str = typer.Option(
        "terminal", "--format", "-f", help="Output format: terminal, json, markdown, sarif, all"
    ),
    output_dir: str = typer.Option(".", "--output", "-o", help="Output directory for reports"),
    test: bool = typer.Option(False, "--test", "-t", help="Enable sandbox testing with Docker"),
    nvd_api_key: str | None = typer.Option(
        None, "--nvd-key", help="NVD API key (or set NVD_API_KEY env var)"
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable verbose logging"),
):
    """CVEA - Orchestrated vulnerability scanning with sandbox testing."""
    path = Path(repo_path).resolve()
    if not path.is_dir():
        console.print(f"[red]Error: {path} is not a directory[/]")
        raise typer.Exit(1)

    config = load_config()
    config.enable_testing = test
    config.testing.enabled = test

    nvd_key = nvd_api_key or os.getenv("NVD_API_KEY")

    _print_banner(path, test)

    result = asyncio.run(_run_scan(str(path), config, nvd_key, verbose))

    if "error" in result:
        console.print(f"[red]Error: {result['error']}[/]")
        raise typer.Exit(1)

    from cvea.types import ScanReport

    report = result.get("report")
    if not report or not isinstance(report, ScanReport):
        console.print("[red]Error: Scan did not produce a valid report[/]")
        raise typer.Exit(1)

    if format == "terminal":
        from cvea.report.terminal import print_scan_report

        print_scan_report(report)
    else:
        paths = generate_report(report, format, output_dir)
        console.print(f"\n[green]Reports saved to {output_dir}[/]")
        for p in paths:
            console.print(f"  [dim]{p.name}[/]")

    sandbox_exports = getattr(report, "sandbox_exports", None)
    if sandbox_exports:
        console.print("\n[bold cyan]Sandbox Exports:[/]")
        for key, export_path in sandbox_exports.items():
            console.print(f"  {key}: [dim]{export_path}[/]")


def _print_banner(path: Path, testing_enabled: bool):
    steps = 6 if testing_enabled else 4
    testing_str = "Enabled" if testing_enabled else "Disabled"

    console.print(
        Panel.fit(
            f"[bold]CVEA Security Scanner[/bold]\n\n"
            f"Repository: {path}\n"
            f"Testing: {testing_str}\n"
            f"Steps: {steps}",
            title="[bold blue]Starting Scan[/bold blue]",
            border_style="blue",
        )
    )
    console.print()


@app.command()
def version():
    """Show CVEA version."""
    console.print(f"cvea v{__version__}")


async def _run_scan(repo_path: str, config, nvd_api_key: str | None, verbose: bool):
    from cvea.orchestrator.graph import build_graph
    from cvea.vulnerability.nvd_client import NVDClient
    from cvea.vulnerability.osv_client import OSVClient

    osv = OSVClient()
    nvd = NVDClient(api_key=nvd_api_key) if nvd_api_key else NVDClient()

    try:
        graph = build_graph(config, osv, nvd)
        result = await graph.ainvoke(
            {
                "repo_path": repo_path,
                "ecosystem": "",
                "deps": [],
                "vulns": [],
                "plans": [],
                "test_results": {},
                "report": None,
                "code_context": {},
                "fix_attempts": 0,
                "sandbox_exports": {},
                "messages": [],
                "done": False,
            }
        )
        return result
    except Exception as e:
        return {"error": str(e)}
    finally:
        await osv.close()
        await nvd.close()


def main_cli():
    app()


if __name__ == "__main__":
    main_cli()
