from __future__ import annotations

import json

from cvea.types import Dependency, ScanReport, Vulnerability


def test_scan_report_creation():
    deps = [
        Dependency(ecosystem="pypi", name="requests", version="2.31.0", is_direct=True),
    ]
    vulns = [
        Vulnerability(
            id="GHSA-xxxx",
            summary="Test vulnerability",
            severity="HIGH",
            cvss_score=7.5,
            affected_package="requests",
            affected_version="2.31.0",
            fixed_version="2.32.0",
            ecosystem="pypi",
        ),
    ]

    report = ScanReport(
        repo_path="/test/repo",
        dependencies=deps,
        vulnerabilities=vulns,
    )

    assert report.repo_path == "/test/repo"
    assert len(report.dependencies) == 1
    assert len(report.vulnerabilities) == 1
    assert report.vulnerabilities[0].severity == "HIGH"


def test_scan_report_json_serialization():
    report = ScanReport(
        repo_path="/test/repo",
        dependencies=[
            Dependency(ecosystem="pypi", name="requests", version="2.31.0", is_direct=True),
        ],
        vulnerabilities=[
            Vulnerability(
                id="GHSA-xxxx",
                summary="Test",
                severity="HIGH",
                affected_package="requests",
                affected_version="2.31.0",
                fixed_version="2.32.0",
                ecosystem="pypi",
            ),
        ],
    )

    json_str = report.model_dump_json()
    parsed = json.loads(json_str)

    assert parsed["repo_path"] == "/test/repo"
    assert len(parsed["dependencies"]) == 1
    assert parsed["dependencies"][0]["name"] == "requests"


def test_scan_report_with_migration_plans():
    from cvea.types import MigrationPlan, TestResult

    report = ScanReport(
        repo_path="/test/repo",
        dependencies=[],
        vulnerabilities=[],
        migration_plans=[
            MigrationPlan(
                package="requests",
                current_version="2.31.0",
                target_version="2.32.0",
                steps=["Update requests to 2.32.0"],
                is_safe=True,
            )
        ],
        test_results={
            "requests": TestResult(
                success=True,
                baseline_passed=1,
                baseline_failed=0,
                after_passed=1,
                after_failed=0,
            )
        },
    )

    assert len(report.migration_plans) == 1
    assert report.migration_plans[0].package == "requests"
    assert "requests" in report.test_results
    assert report.test_results["requests"].success is True
