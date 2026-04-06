from __future__ import annotations

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from cvea.types import MigrationPlan, ScanReport, TestResult, Vulnerability

console = Console()

SEVERITY_COLORS = {
    "CRITICAL": "red",
    "HIGH": "red1",
    "MEDIUM": "yellow",
    "LOW": "green",
    "UNKNOWN": "dim",
}


def print_scan_report(report: ScanReport) -> None:
    console.print()
    console.print(
        Panel.fit(
            f"[bold]CVEA Security Scan Report[/bold]\n"
            f"Repository: {report.repo_path}\n"
            f"Dependencies: {len(report.dependencies)}\n"
            f"Vulnerabilities: {len(report.vulnerabilities)}",
            title="Scan Complete",
            border_style="blue",
        )
    )

    if not report.vulnerabilities:
        console.print("\n[green bold]No vulnerabilities found![/green bold]")
        return

    console.print("\n[bold]Vulnerability Summary[/bold]")
    severity_counts = _count_severities(report.vulnerabilities)
    for severity, count in severity_counts.items():
        color = SEVERITY_COLORS.get(severity, "white")
        console.print(f"  [{color}]{severity}[/]: {count}")

    console.print("\n[bold]Vulnerability Details[/bold]")
    for vuln in report.vulnerabilities:
        _print_vulnerability(vuln)

    if report.migration_plans:
        console.print("\n[bold]Migration Plans[/bold]")
        for plan in report.migration_plans:
            _print_migration_plan(plan)

    if report.test_results:
        console.print("\n[bold]Test Results[/bold]")
        for pkg, result in report.test_results.items():
            _print_test_result(pkg, result)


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


def _print_vulnerability(vuln: Vulnerability) -> None:
    color = SEVERITY_COLORS.get(vuln.severity, "white")
    console.print(f"\n  [{color}][{vuln.severity}][/] [{color}]{vuln.id}[/]")
    console.print(f"    Package: {vuln.affected_package}@{vuln.affected_version}")
    if vuln.cvss_score:
        console.print(f"    CVSS: {vuln.cvss_score}")
    if vuln.summary:
        # Check if summary contains markdown-like formatting
        summary = vuln.summary[:150]
        if any(marker in summary for marker in ["*", "-", "#", "`", "["]):
            try:
                console.print("    Summary:")
                console.print(Markdown(summary))
            except Exception:
                console.print(f"    Summary: {summary}")
        else:
            console.print(f"    Summary: {summary}")
    if vuln.fixed_version:
        console.print(f"    Fixed in: [green]{vuln.fixed_version}[/]")
    else:
        console.print("    Fixed in: [red]No fix available[/]")


def _print_migration_plan(plan: MigrationPlan) -> None:
    console.print(
        f"\n  [bold]{plan.package}[/] {plan.current_version} -> [green]{plan.target_version}[/]"
    )
    if plan.steps:
        console.print("  [bold]Steps:[/]")
        for i, step in enumerate(plan.steps, 1):
            # Check if step contains markdown-like formatting
            if any(marker in step for marker in ["*", "-", "#", "`", "["]):
                try:
                    console.print(Markdown(f"  {i}. {step}"))
                except Exception:
                    console.print(f"    {i}. {step}")
            else:
                console.print(f"    {i}. {step}")
    if plan.breaking_changes:
        console.print("  [yellow]Breaking changes:[/]")
        for change in plan.breaking_changes:
            # Check if breaking change contains markdown-like formatting
            if any(marker in change for marker in ["*", "-", "#", "`", "["]):
                try:
                    console.print(Markdown(f"  - {change}"))
                except Exception:
                    console.print(f"    - {change}")
            else:
                console.print(f"    - {change}")


def _print_test_result(pkg: str, result: TestResult) -> None:
    status = "[green]PASS[/]" if result.success else "[red]FAIL[/]"
    console.print(f"\n  {pkg}: {status}")
    console.print(
        f"    Baseline: {result.baseline_passed} passed, {result.baseline_failed} failed "
        f"({result.baseline_duration:.1f}s)"
    )
    console.print(
        f"    After:    {result.after_passed} passed, {result.after_failed} failed "
        f"({result.after_duration:.1f}s)"
    )
    if result.errors:
        for err in result.errors:
            console.print(f"    [red]Error:[/] {err}")


def print_sandbox_exports(report: ScanReport) -> None:
    if not hasattr(report, "sandbox_exports") or not report.sandbox_exports:
        return

    console.print("\n[bold cyan]Sandbox Exports[/bold cyan]")
    console.print("The following sandboxed projects are available for testing:")
    console.print()

    for key, export_path in report.sandbox_exports.items():
        console.print(f"  [green]{key}[/]")
        console.print(f"    Location: {export_path}")
        console.print("    Contains: Project with applied fixes + Dockerfile")
        console.print()
