from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.table import Table

from cvea.config import Config
from cvea.fixer.code_context import find_code_usages
from cvea.fixer.patcher import generate_patches
from cvea.fixer.planner import plan_migrations
from cvea.llm.provider import LLMProvider
from cvea.orchestrator.progress import WorkflowLogger
from cvea.orchestrator.state import AgentState
from cvea.sandbox.exporter import export_sandboxed_project
from cvea.sandbox.runner import SandboxRunner
from cvea.scanner import scan_repository
from cvea.scanner.base import detect_ecosystem
from cvea.types import ScanReport
from cvea.vulnerability import lookup_vulnerabilities

logger = logging.getLogger(__name__)
console = Console()
workflow_logger = WorkflowLogger(console)


async def scan_node(state: AgentState) -> dict:
    repo_path = Path(state["repo_path"])
    deps = scan_repository(repo_path)
    ecosystem = detect_ecosystem(repo_path)

    console.print(f"[bold]Scanner:[/] Detected [cyan]{ecosystem}[/cyan] project")
    console.print(f"[bold]Scanner:[/] Found [yellow]{len(deps)}[/yellow] dependencies")

    table = Table(title="Dependencies Found", show_header=True)
    table.add_column("Package", style="cyan")
    table.add_column("Version", style="white")
    table.add_column("Type", style="dim")

    for dep in deps[:10]:
        dep_type = "direct" if dep.is_direct else "transitive"
        table.add_row(dep.name, dep.version, dep_type)

    if len(deps) > 10:
        table.add_row(f"... ({len(deps) - 10} more)", "", "")

    console.print(table)
    console.print()

    logger.info(f"Scanned {len(deps)} dependencies from {ecosystem} project")

    return {
        "deps": deps,
        "ecosystem": ecosystem or "",
    }


async def lookup_node(state: AgentState, osv_client: Any, nvd_client: Any | None = None) -> dict:
    deps = state["deps"]

    console.print("[bold]Vulnerability Lookup:[/] Querying OSV.dev...")
    vulns = await lookup_vulnerabilities(deps, osv_client, nvd_client)

    console.print(
        f"[bold]Vulnerability Lookup:[/] Found [yellow]{len(vulns)}[/yellow] vulnerabilities"
    )

    if vulns:
        from cvea.types import Vulnerability

        severity_colors = {
            "CRITICAL": "red",
            "HIGH": "red1",
            "MEDIUM": "yellow",
            "LOW": "green",
            "UNKNOWN": "dim",
        }

        vulns_by_pkg: dict[str, list[Vulnerability]] = {}
        for v in vulns:
            key = f"{v.affected_package}@{v.affected_version}"
            vulns_by_pkg.setdefault(key, []).append(v)

        for pkg, pkg_vulns in vulns_by_pkg.items():
            console.print(f"  [bold]{pkg}:[/]")
            for v in pkg_vulns:
                color = severity_colors.get(v.severity, "white")
                severity_str = f"[{color}]{v.severity}[/]"
                fixed_str = f" -> {v.fixed_version}" if v.fixed_version else " (no fix)"
                console.print(f"    {severity_str} {v.id}{fixed_str}")
                if v.summary:
                    summary = v.summary[:80] + "..." if len(v.summary) > 80 else v.summary
                    console.print(f"      {summary}")

    console.print()

    logger.info(f"Found {len(vulns)} vulnerabilities")

    return {"vulns": vulns}


async def code_context_node(state: AgentState) -> dict:
    vulns = state.get("vulns", [])
    repo_path = Path(state["repo_path"])
    ecosystem = state.get("ecosystem", "")

    console.print("[bold]Code Context:[/] Scanning for package usages in codebase...")

    code_context: dict[str, str] = {}
    packages_scanned: set[str] = set()

    for vuln in vulns:
        if not vuln.fixed_version:
            continue
        key = f"{vuln.ecosystem}:{vuln.affected_package}"

        if key in code_context or key in packages_scanned:
            continue
        packages_scanned.add(key)

        console.print(f"  Looking for {vuln.affected_package}...")
        usages = find_code_usages(vuln.affected_package, str(repo_path), ecosystem)
        if usages:
            code_context[key] = usages
            lines = usages.strip().split("\n")
            console.print(f"    Found {len(lines)} usage(s)")

    console.print(f"[bold]Code Context:[/] Total packages with usages: {len(code_context)}")
    console.print()

    return {"code_context": code_context}


async def fix_node(state: AgentState, llm: LLMProvider | None = None) -> dict:
    vulns = state.get("vulns", [])
    code_context = state.get("code_context", {})
    ecosystem = state.get("ecosystem", "")

    console.print("[bold]Fix Agent:[/] Analyzing vulnerabilities and generating migration plans...")

    if llm:
        console.print("  [dim]Using LLM to analyze fix options and breaking changes...[/dim]")
    else:
        console.print("  [dim]No LLM configured - generating basic migration plans...[/dim]")

    plans = plan_migrations(vulns, code_context, ecosystem, llm)

    console.print(f"[bold]Fix Agent:[/] Generated [yellow]{len(plans)}[/yellow] migration plan(s)")

    for plan in plans:
        console.print(f"  {plan.package} {plan.current_version} -> [green]{plan.target_version}[/]")
        if plan.steps:
            console.print(f"    Steps: {len(plan.steps)}")
        if plan.breaking_changes:
            console.print(f"    [yellow]Breaking changes:[/] {len(plan.breaking_changes)}")

    console.print()

    logger.info(f"Generated {len(plans)} migration plans")

    return {"plans": plans}


async def test_node(
    state: AgentState,
    config: Config,
    sandbox_runner: SandboxRunner,
) -> dict:
    repo_path = Path(state["repo_path"])
    ecosystem = state.get("ecosystem", "")
    plans = state.get("plans", [])
    deps = state.get("deps", [])

    if not ecosystem or not plans:
        console.print("[yellow]Skipping tests - no plans or ecosystem[/yellow]")
        return {"test_results": {}}

    console.print("[bold]Sandbox:[/] Building Docker environments and running tests...")

    results = sandbox_runner.run_tests(repo_path, ecosystem, plans, deps)

    console.print(f"[bold]Sandbox:[/] Completed {len(results)} test(s)")

    for key, result in results.items():
        status = "[green]PASS[/]" if result.success else "[red]FAIL[/]"
        console.print(f"  {key}: {status}")
        baseline_info = (
            f"Baseline: {result.baseline_passed} passed, "
            f"{result.baseline_failed} failed ({result.baseline_duration:.1f}s)"
        )
        after_info = (
            f"After fix: {result.after_passed} passed, "
            f"{result.after_failed} failed ({result.after_duration:.1f}s)"
        )
        console.print(f"    {baseline_info}")
        console.print(f"    {after_info}")
        if result.errors:
            for err in result.errors:
                console.print(f"    [red]Error:[/] {err}")

    console.print()

    logger.info(f"Completed sandbox tests for {len(results)} migrations")

    return {"test_results": results}


async def fix_loop_node(
    state: AgentState,
    llm: LLMProvider | None = None,
    max_attempts: int = 3,
) -> dict:
    test_results = state.get("test_results", {})
    fix_attempts = state.get("fix_attempts", 0)

    console.print(f"[bold]Fix Loop:[/] Attempt {fix_attempts + 1}/{max_attempts}")

    failed_plans = []
    for key, result in test_results.items():
        if not result.success and result.errors:
            parts = key.split(":")
            pkg = parts[0] if parts else "unknown"
            failed_plans.append({"package": pkg, "errors": result.errors, "key": key})
            console.print(f"  [red]Failed:[/] {key}")
            for err in result.errors[:2]:
                console.print(f"    {err[:100]}")

    if not failed_plans:
        console.print("  [green]All tests passed![/green]")
        console.print()
        return {"fix_attempts": fix_attempts + 1}

    if fix_attempts >= max_attempts:
        console.print(f"  [yellow]Max fix attempts ({max_attempts}) reached[/yellow]")
        console.print()
        return {"fix_attempts": fix_attempts + 1}

    console.print(f"  [bold]Fixing {len(failed_plans)} failed plan(s) with LLM...[/]")

    code_context = state.get("code_context", {})
    new_plans = []

    for fp in failed_plans:
        pkg = fp["package"]
        errors = fp["errors"]
        code_ctx = ""
        for key, val in code_context.items():
            if pkg in key:
                code_ctx = val
                break

        if llm and code_ctx and errors:
            console.print(f"  Generating patches for {pkg}...")
            patches = generate_patches(pkg, errors, code_ctx, llm)
            logger.info(f"Generated {len(patches)} patches for {pkg}")

        new_plans.extend(state.get("plans", []))

    console.print()

    return {
        "fix_attempts": fix_attempts + 1,
        "plans": new_plans,
    }


def should_retry(state: AgentState) -> str:
    max_attempts = 3
    fix_attempts = state.get("fix_attempts", 0)
    test_results = state.get("test_results", {})

    any_failed = any(not r.success for r in test_results.values())

    if any_failed and fix_attempts < max_attempts:
        return "retry"

    return "done"


async def report_node(state: AgentState, llm: LLMProvider | None = None) -> dict:
    repo_path = str(Path(state["repo_path"]))
    deps = state.get("deps", [])
    vulns = state.get("vulns", [])
    plans = state.get("plans", [])
    test_results = state.get("test_results", {})
    sandbox_exports = state.get("sandbox_exports", {})

    from cvea.types import TestResult

    converted_results = {}
    for k, v in test_results.items():
        if hasattr(v, "success"):
            converted_results[k] = TestResult(
                success=v.success,
                baseline_passed=v.baseline_passed,
                baseline_failed=v.baseline_failed,
                after_passed=v.after_passed,
                after_failed=v.after_failed,
                baseline_duration=v.baseline_duration,
                after_duration=v.after_duration,
                errors=v.errors or [],
                output=v.output or "",
            )
        else:
            converted_results[k] = v

    report = ScanReport(
        repo_path=repo_path,
        dependencies=deps,
        vulnerabilities=vulns,
        migration_plans=plans,
        test_results=converted_results,
    )

    report.sandbox_exports = sandbox_exports

    console.print("[bold]Report:[/] Finalizing scan report...")
    console.print(f"  Vulnerabilities found: {len(vulns)}")
    console.print(f"  Migration plans: {len(plans)}")
    if test_results:
        passed = sum(1 for r in test_results.values() if r.success)
        failed = sum(1 for r in test_results.values() if not r.success)
        console.print(f"  Tests: {passed} passed, {failed} failed")
    if sandbox_exports:
        console.print(f"  Sandbox exports: {len(sandbox_exports)}")
    console.print()

    if llm and vulns:
        logger.info(f"Generated report with {len(vulns)} vulnerabilities")

    return {"report": report, "done": True}


async def export_node(state: AgentState, output_dir: str) -> dict:
    test_results = state.get("test_results", {})
    plans = state.get("plans", [])
    ecosystem = state.get("ecosystem", "")

    console.print("[bold]Export:[/] Creating sandboxed project exports...")

    sandbox_exports: dict[str, str] = {}

    if not output_dir:
        output_dir = "~/Documents/cvea/sandbox_exports"

    output_path = Path(output_dir).expanduser().resolve()

    for key, result in test_results.items():
        if not result:
            continue

        parts = key.split(":")
        if len(parts) < 2:
            continue

        pkg = parts[0]
        plan = next((p for p in plans if p.package == pkg), None)

        if not plan:
            continue

        dockerfile_content = getattr(result, "dockerfile_content", None)
        sandbox_path = getattr(result, "sandbox_path", None)

        if not dockerfile_content or not sandbox_path:
            continue

        export_path = export_sandboxed_project(
            sandbox_path=sandbox_path,
            output_dir=output_path,
            ecosystem=ecosystem,
            plan=plan,
            dockerfile_content=dockerfile_content,
        )
        sandbox_exports[key] = str(export_path)
        console.print(f"  Exported: {key} -> {export_path}")

    console.print(f"[bold]Export:[/] Exported {len(sandbox_exports)} sandbox project(s)")
    console.print()

    logger.info(f"Exported {len(sandbox_exports)} sandbox projects")

    return {"sandbox_exports": sandbox_exports}
