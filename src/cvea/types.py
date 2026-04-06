from __future__ import annotations

from pydantic import BaseModel, Field


class Dependency(BaseModel):
    ecosystem: str
    name: str
    version: str
    is_direct: bool = True
    manifest_path: str = ""


class Vulnerability(BaseModel):
    id: str
    summary: str = ""
    details: str = ""
    severity: str = "UNKNOWN"
    cvss_score: float | None = None
    affected_package: str = ""
    affected_version: str = ""
    fixed_version: str | None = None
    ecosystem: str = ""
    references: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)


class MigrationPlan(BaseModel):
    package: str
    current_version: str
    target_version: str
    steps: list[str] = Field(default_factory=list)
    breaking_changes: list[str] = Field(default_factory=list)
    is_safe: bool = False
    notes: str = ""


class TestResult(BaseModel):
    success: bool
    baseline_passed: int = 0
    baseline_failed: int = 0
    after_passed: int = 0
    after_failed: int = 0
    baseline_duration: float = 0.0
    after_duration: float = 0.0
    errors: list[str] = Field(default_factory=list)
    output: str = ""


class ScanReport(BaseModel):
    repo_path: str
    dependencies: list[Dependency] = Field(default_factory=list)
    vulnerabilities: list[Vulnerability] = Field(default_factory=list)
    migration_plans: list[MigrationPlan] = Field(default_factory=list)
    test_results: dict[str, TestResult] = Field(default_factory=dict)
    scan_duration: float = 0.0
    sandbox_exports: dict[str, str] = Field(default_factory=dict)
