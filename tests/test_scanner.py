from __future__ import annotations

from pathlib import Path

from cvea.scanner import scan_repository
from cvea.scanner.base import detect_ecosystem


def test_detect_ecosystem_python(python_project: Path):
    ecosystem = detect_ecosystem(python_project)
    assert ecosystem == "pypi"


def test_detect_ecosystem_npm(npm_project: Path):
    ecosystem = detect_ecosystem(npm_project)
    assert ecosystem == "npm"


def test_detect_ecosystem_empty(temp_repo: Path):
    ecosystem = detect_ecosystem(temp_repo)
    assert ecosystem is None


def test_scan_python_requirements(python_project: Path):
    deps = scan_repository(python_project)

    assert len(deps) == 2
    names = {d.name for d in deps}
    assert "requests" in names
    assert "pillow" in names

    req_dep = next(d for d in deps if d.name == "requests")
    assert req_dep.version == "2.31.0"
    assert req_dep.ecosystem == "pypi"
    assert req_dep.is_direct is True


def test_scan_npm_package(npm_project: Path):
    deps = scan_repository(npm_project)

    assert len(deps) >= 1
    names = {d.name for d in deps}
    assert "express" in names

    express_dep = next(d for d in deps if d.name == "express")
    assert express_dep.version == "4.17.0"
    assert express_dep.ecosystem == "npm"


def test_scan_empty_repo(temp_repo: Path):
    deps = scan_repository(temp_repo)
    assert len(deps) == 0
