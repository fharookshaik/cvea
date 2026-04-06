from __future__ import annotations

from pathlib import Path

from cvea.types import ScanReport


def generate_report(report: ScanReport, fmt: str, output_dir: str | Path) -> list[Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []

    if fmt in ("json", "all"):
        from cvea.report.json import generate_json_report

        paths.append(generate_json_report(report, output_dir / "report.json"))

    if fmt in ("markdown", "md", "all"):
        from cvea.report.markdown import generate_markdown_report

        paths.append(generate_markdown_report(report, output_dir / "report.md"))

    if fmt in ("terminal", "cli", "all"):
        from cvea.report.terminal import print_scan_report

        print_scan_report(report)

    if fmt in ("sarif", "all"):
        from cvea.report.sarif import generate_sarif_report

        paths.append(generate_sarif_report(report, output_dir / "report.sarif"))

    return paths
