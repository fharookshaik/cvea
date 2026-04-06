from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from cvea.types import Dependency


class BaseScanner(ABC):
    ecosystem: str = ""
    manifest_files: list[str] = []
    lock_files: list[str] = []

    @abstractmethod
    def detect(self, repo_path: Path) -> list[Path]: ...

    @abstractmethod
    def parse(self, manifest_path: Path) -> list[Dependency]: ...

    def scan(self, repo_path: Path) -> list[Dependency]:
        manifests = self.detect(repo_path)
        deps: list[Dependency] = []
        for manifest in manifests:
            deps.extend(self.parse(manifest))
        return deps


def detect_ecosystem(repo_path: Path) -> str | None:
    if (repo_path / "package.json").exists():
        return "npm"
    if (repo_path / "requirements.txt").exists() or (repo_path / "pyproject.toml").exists():
        return "pypi"
    if (repo_path / "go.mod").exists():
        return "go"
    if (repo_path / "Pipfile").exists() or (repo_path / "poetry.lock").exists():
        return "pypi"
    if (repo_path / "Cargo.toml").exists():
        return "crates.io"
    return None
