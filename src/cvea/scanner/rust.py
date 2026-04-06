from __future__ import annotations

from pathlib import Path

import tomlkit

from cvea.scanner.base import BaseScanner
from cvea.types import Dependency


class RustScanner(BaseScanner):
    ecosystem = "crates.io"
    manifest_files = ["Cargo.toml"]
    lock_files = ["Cargo.lock"]

    def detect(self, repo_path: Path) -> list[Path]:
        return list(repo_path.rglob("Cargo.toml"))

    def parse(self, manifest_path: Path) -> list[Dependency]:
        deps: list[Dependency] = []
        data = tomlkit.parse(manifest_path.read_text())

        for section in ["dependencies", "dev-dependencies", "build-dependencies"]:
            for name, spec in data.get(section, {}).items():
                version = _extract_version(spec)
                deps.append(
                    Dependency(
                        ecosystem=self.ecosystem,
                        name=name,
                        version=version,
                        is_direct=True,
                        manifest_path=str(manifest_path),
                    )
                )

        lock_path = manifest_path.parent / "Cargo.lock"
        if lock_path.exists():
            deps.extend(self._parse_lockfile(lock_path, {d.name for d in deps}))

        return deps

    def _parse_lockfile(self, lock_path: Path, direct_deps: set[str]) -> list[Dependency]:
        deps: list[Dependency] = []
        data = tomlkit.parse(lock_path.read_text())

        for pkg in data.get("package", []):
            name = pkg.get("name", "")
            version = pkg.get("version", "0.0.0")
            if name in direct_deps:
                continue
            deps.append(
                Dependency(
                    ecosystem=self.ecosystem,
                    name=name,
                    version=version,
                    is_direct=False,
                    manifest_path=str(lock_path),
                )
            )

        return deps


def _extract_version(spec) -> str:
    if isinstance(spec, str):
        return spec.lstrip("^~>=<! ").split(" ")[0] or "0.0.0"
    if isinstance(spec, dict):
        return spec.get("version", "0.0.0").lstrip("^~>=<! ").split(" ")[0]
    return "0.0.0"
