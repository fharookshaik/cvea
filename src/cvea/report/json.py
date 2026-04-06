from __future__ import annotations

from pathlib import Path

from cvea.types import ScanReport


def generate_json_report(report: ScanReport, output_path: str | Path) -> Path:
    output_path = Path(output_path)
    output_path.write_text(report.model_dump_json(indent=2))
    return output_path
