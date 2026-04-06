from __future__ import annotations

import time
from dataclasses import dataclass, field

from rich.console import Console
from rich.progress import Progress
from rich.table import Table

console = Console()


@dataclass
class StepResult:
    name: str
    start_time: float = 0.0
    end_time: float = 0.0
    details: list[str] = field(default_factory=list)
    success: bool = True
    error: str | None = None


class ProgressTracker:
    def __init__(self, total_steps: int, repo_path: str, testing_enabled: bool = False):
        self.total_steps = total_steps
        self.repo_path = repo_path
        self.testing_enabled = testing_enabled
        self.current_step = 0
        self.start_time = time.time()
        self.steps: list[StepResult] = []
        self._progress: Progress | None = None

    def start(self):
        self.start_time = time.time()
        self._print_banner()
        self.current_step = 0

    def _print_banner(self):
        console.print()
        console.print(
            f"[bold blue]CVEA Security Scanner[/bold blue] | "
            f"Repository: {self.repo_path} | "
            f"Testing: {'Enabled' if self.testing_enabled else 'Disabled'}"
        )
        console.print()

    def step_start(self, name: str, description: str = ""):
        self.current_step += 1
        step = StepResult(name=name, start_time=time.time())
        self.steps.append(step)

        console.print(f"[bold]Step {self.current_step}/{self.total_steps}:[/] {name}")
        if description:
            console.print(f"  {description}")
        console.print()

    def step_detail(self, detail: str):
        if self.steps:
            self.steps[-1].details.append(detail)
        console.print(f"  {detail}")

    def step_complete(self, summary: str = ""):
        if self.steps:
            step = self.steps[-1]
            step.end_time = time.time()
            duration = step.end_time - step.start_time

            if step.details:
                for detail in step.details:
                    console.print(f"  {detail}")

            if summary:
                console.print(f"  [green]Complete:[/] {summary}")
            console.print(f"  [dim]({duration:.1f}s)[/dim]")
            console.print()

    def step_error(self, error: str):
        if self.steps:
            step = self.steps[-1]
            step.end_time = time.time()
            step.success = False
            step.error = error

        console.print(f"  [red]Error:[/] {error}")
        console.print()

    def finish(self):
        total_duration = time.time() - self.start_time
        console.print()
        scan_complete = (
            f"Scan Complete | Duration: {total_duration:.1f}s | Steps: {self.current_step}"
        )
        console.print(f"[bold]{scan_complete}[/bold]")

    def print_summary(
        self,
        vulns_found: int = 0,
        vulns_by_severity: dict[str, int] | None = None,
        fixes_generated: int = 0,
        tests_passed: int = 0,
        tests_failed: int = 0,
    ):
        if vulns_by_severity is None:
            vulns_by_severity = {}

        table = Table(title="Scan Summary", show_header=True, header_style="bold")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="white")

        table.add_row("Total Vulnerabilities", str(vulns_found))
        for severity in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]:
            if severity in vulns_by_severity:
                table.add_row(f"  {severity}", str(vulns_by_severity[severity]))

        table.add_row("Migration Plans Generated", str(fixes_generated))

        if self.testing_enabled:
            table.add_row("Tests Passed", str(tests_passed))
            table.add_row("Tests Failed", str(tests_failed))

        table.add_row("Total Duration", f"{time.time() - self.start_time:.1f}s")

        console.print()
        console.print(table)


class WorkflowLogger:
    def __init__(self, console: Console | None = None):
        self.console = console or Console()

    def log_scanner(self, ecosystem: str, deps_count: int):
        self.console.print(
            f"[bold]Scanner:[/] Detected {ecosystem} project with {deps_count} dependencies"
        )

    def log_vulnerability_lookup(self, vulns_found: int, vulns_by_pkg: dict[str, int]):
        self.console.print(f"[bold]Vulnerability Lookup:[/] Found {vulns_found} vulnerabilities")
        for pkg, count in vulns_by_pkg.items():
            self.console.print(f"  - {pkg}: {count} vulnerability(ies)")

    def log_code_context(self, pkg: str, usages_found: int):
        self.console.print(
            f"[bold]Code Context:[/] Found {usages_found} usage(s) of {pkg} in codebase"
        )

    def log_llm_fix(self, pkg: str, current_ver: str, target_ver: str):
        ver_info = f"{current_ver} -> {target_ver}"
        self.console.print(f"[bold]LLM Fix Agent:[/] Migration plan for {pkg} ({ver_info})")

    def log_sandbox_start(self, pkg: str):
        self.console.print(f"[bold]Sandbox:[/] Building Docker environment for {pkg}...")

    def log_sandbox_test(self, pkg: str, passed: int, failed: int, duration: float):
        status = "[green]PASSED[/]" if failed == 0 else "[red]FAILED[/]"
        test_info = f"{passed} passed, {failed} failed in {duration:.1f}s"
        self.console.print(f"[bold]Sandbox Test:[/] {pkg} {status} ({test_info})")

    def log_export(self, pkg: str, export_path: str):
        self.console.print(f"[bold]Export:[/] Sandboxed project saved to {export_path}")

    def log_report(self, formats: list[str]):
        self.console.print(f"[bold]Reports:[/] Generated {', '.join(formats)}")
