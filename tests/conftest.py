from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

from cvea.types import Dependency, MigrationPlan, TestResult, Vulnerability

os.environ.setdefault("OPENROUTER_API_KEY", "test-key-for-testing")


@pytest.fixture
def temp_repo():
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def python_project(temp_repo):
    req_file = temp_repo / "requirements.txt"
    req_file.write_text("requests==2.31.0\npillow==9.0.0\n")
    return temp_repo


@pytest.fixture
def npm_project(temp_repo):
    pkg_json = temp_repo / "package.json"
    pkg_json.write_text('{"name": "test", "dependencies": {"express": "4.17.0"}}')
    return temp_repo


@pytest.fixture
def sample_deps():
    return [
        Dependency(ecosystem="pypi", name="requests", version="2.31.0", is_direct=True),
        Dependency(ecosystem="pypi", name="pillow", version="9.0.0", is_direct=True),
        Dependency(ecosystem="npm", name="express", version="4.17.0", is_direct=True),
    ]


@pytest.fixture
def sample_vulns():
    return [
        Vulnerability(
            id="GHSA-3f63-hfp8-52jq",
            summary="Arbitrary Code Execution in Pillow",
            severity="CRITICAL",
            cvss_score=9.8,
            affected_package="pillow",
            affected_version="9.0.0",
            fixed_version="10.2.0",
            ecosystem="pypi",
        ),
        Vulnerability(
            id="GHSA-9hjg-9r4m-mvj7",
            summary="Requests vulnerable to .netrc credentials leak",
            severity="MODERATE",
            cvss_score=6.5,
            affected_package="requests",
            affected_version="2.31.0",
            fixed_version="2.32.4",
            ecosystem="pypi",
        ),
    ]


@pytest.fixture
def sample_migration_plan():
    return MigrationPlan(
        package="pillow",
        current_version="9.0.0",
        target_version="10.3.0",
        steps=[
            "Update pillow from 9.0.0 to 10.3.0",
            "Run pip install pillow==10.3.0",
            "Verify image processing works",
        ],
        breaking_changes=["Image.MAX_IMAGE_PIXELS renamed to Image.MAX_PIXELS"],
        is_safe=True,
        notes="Fixes 11 vulnerabilities",
    )


@pytest.fixture
def sample_test_result():
    return TestResult(
        success=True,
        baseline_passed=1,
        baseline_failed=0,
        after_passed=1,
        after_failed=0,
        baseline_duration=0.5,
        after_duration=0.6,
        errors=[],
        output="All tests passed",
    )
