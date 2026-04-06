from __future__ import annotations

from typing import TypedDict

from cvea.types import Dependency, MigrationPlan, ScanReport, TestResult, Vulnerability


class AgentState(TypedDict):
    repo_path: str
    ecosystem: str
    deps: list[Dependency]
    vulns: list[Vulnerability]
    plans: list[MigrationPlan]
    test_results: dict[str, TestResult]
    report: ScanReport | None
    code_context: dict[str, str]
    fix_attempts: int
    sandbox_exports: dict[str, str]
    messages: list[dict[str, str]]
    done: bool
