from __future__ import annotations

import json
from pathlib import Path

from cvea.types import ScanReport, Vulnerability


def generate_sarif_report(report: ScanReport, output_path: str | Path) -> Path:
    output_path = Path(output_path)

    sarif = {
        "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/sarif-schema-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "CVEA",
                        "fullName": "CVEA - Vulnerability Scanner",
                        "version": "0.1.0",
                        "informationUri": "https://github.com/your-org/cvea",
                        "rules": _build_rules(report.vulnerabilities),
                    }
                },
                "results": _build_results(report.vulnerabilities, report.repo_path),
            }
        ],
    }

    output_path.write_text(json.dumps(sarif, indent=2))
    return output_path


def _build_rules(vulns: list[Vulnerability]) -> list[dict]:
    seen: set[str] = set()
    rules: list[dict] = []

    for v in vulns:
        if v.id in seen:
            continue
        seen.add(v.id)

        rules.append(
            {
                "id": v.id,
                "name": v.id,
                "shortDescription": {"text": v.summary or v.id},
                "fullDescription": {"text": v.details or v.summary or v.id},
                "defaultConfiguration": {
                    "level": _severity_to_sarif_level(v.severity),
                },
                "helpUri": v.references[0] if v.references else "",
                "properties": {
                    "cvss_score": v.cvss_score,
                    "severity": v.severity,
                    "fixed_version": v.fixed_version,
                },
            }
        )

    return rules


def _build_results(vulns: list[Vulnerability], repo_path: str) -> list[dict]:
    results: list[dict] = []

    for v in vulns:
        results.append(
            {
                "ruleId": v.id,
                "ruleIndex": 0,
                "level": _severity_to_sarif_level(v.severity),
                "message": {
                    "text": (
                        f"{v.affected_package}@{v.affected_version} is affected by "
                        f"{v.id} ({v.severity}). "
                    )
                    + (f"Fixed in: {v.fixed_version}" if v.fixed_version else "No fix available.")
                },
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {
                                "uri": v.affected_package,
                                "uriBaseId": "%SRCROOT%",
                            }
                        }
                    }
                ],
                "properties": {
                    "package": v.affected_package,
                    "version": v.affected_version,
                    "fixed_version": v.fixed_version,
                    "ecosystem": v.ecosystem,
                },
            }
        )

    return results


def _severity_to_sarif_level(severity: str) -> str:
    mapping = {
        "CRITICAL": "error",
        "HIGH": "error",
        "MEDIUM": "warning",
        "LOW": "note",
        "UNKNOWN": "warning",
    }
    return mapping.get(severity.upper(), "warning")
