from __future__ import annotations

from pathlib import Path

from cvea.types import MigrationPlan, ScanReport, TestResult, Vulnerability


def generate_markdown_report(report: ScanReport, output_path: str | Path) -> Path:
    output_path = Path(output_path)
    lines: list[str] = []

    lines.append("# CVEA Security Scan Report\n")
    lines.append(f"**Repository:** {report.repo_path}\n")
    lines.append(f"**Dependencies:** {len(report.dependencies)}\n")
    lines.append(f"**Vulnerabilities:** {len(report.vulnerabilities)}\n")
    lines.append("")

    if not report.vulnerabilities:
        lines.append("## Result\n")
        lines.append("No vulnerabilities found!\n")
    else:
        lines.append("## Vulnerability Summary\n")
        severity_counts = _count_severities(report.vulnerabilities)
        for severity, count in severity_counts.items():
            lines.append(f"- **{severity}:** {count}")
        lines.append("")

        lines.append("## Vulnerability Details\n")
        for vuln in report.vulnerabilities:
            lines.extend(_vuln_to_markdown(vuln))

        if report.migration_plans:
            lines.append("## Migration Plans\n")
            for plan in report.migration_plans:
                lines.extend(_plan_to_markdown(plan))

        if report.test_results:
            lines.append("## Test Results\n")
            for pkg, result in report.test_results.items():
                lines.extend(_test_to_markdown(pkg, result))

    output_path.write_text("\n".join(lines))
    return output_path


def _count_severities(vulns: list[Vulnerability]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for v in vulns:
        counts[v.severity] = counts.get(v.severity, 0) + 1
    return dict(
        sorted(
            counts.items(),
            key=lambda x: {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "UNKNOWN": 4}.get(
                x[0], 5
            ),
        )
    )


def _vuln_to_markdown(vuln: Vulnerability) -> list[str]:
    lines: list[str] = []
    lines.append(f"### {vuln.id} ({vuln.severity})\n")
    lines.append(f"- **Package:** {vuln.affected_package}@{vuln.affected_version}")
    if vuln.cvss_score:
        lines.append(f"- **CVSS:** {vuln.cvss_score}")
    if vuln.summary:
        lines.append(f"- **Summary:** {vuln.summary}")
    if vuln.fixed_version:
        lines.append(f"- **Fixed in:** {vuln.fixed_version}")
    else:
        lines.append("- **Fixed in:** No fix available")
    if vuln.references:
        lines.append("- **References:**")
        for ref in vuln.references[:5]:
            lines.append(f"  - {ref}")
    lines.append("")
    return lines


def _plan_to_markdown(plan: MigrationPlan) -> list[str]:
    lines: list[str] = []
    lines.append(f"### {plan.package} {plan.current_version} -> {plan.target_version}\n")
    for i, step in enumerate(plan.steps, 1):
        lines.append(f"{i}. {step}")
    if plan.breaking_changes:
        lines.append("\n**Breaking changes:**")
        for change in plan.breaking_changes:
            lines.append(f"- {change}")
    if plan.notes:
        lines.append(f"\n**Notes:** {plan.notes}")
    lines.append("")
    return lines


def _test_to_markdown(pkg: str, result: TestResult) -> list[str]:
    lines: list[str] = []
    status = "PASS" if result.success else "FAIL"
    lines.append(f"### {pkg}: {status}\n")
    lines.append(
        f"- **Baseline:** {result.baseline_passed} passed, "
        f"{result.baseline_failed} failed ({result.baseline_duration:.1f}s)"
    )
    lines.append(
        f"- **After upgrade:** {result.after_passed} passed, "
        f"{result.after_failed} failed ({result.after_duration:.1f}s)"
    )
    if result.errors:
        lines.append("\n**Errors:**")
        for err in result.errors:
            lines.append(f"- {err}")
    lines.append("")
    return lines
