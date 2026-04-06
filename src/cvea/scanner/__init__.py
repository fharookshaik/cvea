from __future__ import annotations

from pathlib import Path

from cvea.scanner.base import BaseScanner
from cvea.scanner.go import GoScanner
from cvea.scanner.npm import NpmScanner
from cvea.scanner.python import PythonScanner
from cvea.scanner.rust import RustScanner
from cvea.types import Dependency

SCANNERS: list[type[BaseScanner]] = [
    NpmScanner,
    PythonScanner,
    GoScanner,
    RustScanner,
]


def scan_repository(repo_path: str | Path) -> list[Dependency]:
    repo_path = Path(repo_path)
    if not repo_path.is_dir():
        raise ValueError(f"Path is not a directory: {repo_path}")

    all_deps: list[Dependency] = []
    for scanner_cls in SCANNERS:
        scanner = scanner_cls()
        all_deps.extend(scanner.scan(repo_path))

    return all_deps
