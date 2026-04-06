from __future__ import annotations

import json
from pathlib import Path

from cvea.scanner.base import BaseScanner
from cvea.types import Dependency


class NpmScanner(BaseScanner):
    ecosystem = "npm"
    manifest_files = ["package.json"]
    lock_files = ["package-lock.json", "yarn.lock", "pnpm-lock.yaml"]

    def detect(self, repo_path: Path) -> list[Path]:
        return list(repo_path.rglob("package.json"))

    def parse(self, manifest_path: Path) -> list[Dependency]:
        deps: list[Dependency] = []
        data = json.loads(manifest_path.read_text())

        for dep_name, dep_version in data.get("dependencies", {}).items():
            deps.append(
                Dependency(
                    ecosystem=self.ecosystem,
                    name=dep_name,
                    version=_clean_version(dep_version),
                    is_direct=True,
                    manifest_path=str(manifest_path),
                )
            )

        for dep_name, dep_version in data.get("devDependencies", {}).items():
            deps.append(
                Dependency(
                    ecosystem=self.ecosystem,
                    name=dep_name,
                    version=_clean_version(dep_version),
                    is_direct=True,
                    manifest_path=str(manifest_path),
                )
            )

        lock_path = manifest_path.parent / "package-lock.json"
        if lock_path.exists():
            deps.extend(self._parse_lockfile(lock_path))

        yarn_lock = manifest_path.parent / "yarn.lock"
        if yarn_lock.exists():
            deps.extend(self._parse_yarn_lock(yarn_lock))

        return deps

    def _parse_lockfile(self, lock_path: Path) -> list[Dependency]:
        deps: list[Dependency] = []
        data = json.loads(lock_path.read_text())
        packages = data.get("packages", {})
        for pkg_path, pkg_info in packages.items():
            if not pkg_path:
                continue
            name = pkg_info.get("name", pkg_path.lstrip("node_modules/"))
            version = pkg_info.get("version", "0.0.0")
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

    def _parse_yarn_lock(self, lock_path: Path) -> list[Dependency]:
        deps: list[Dependency] = []
        content = lock_path.read_text()
        current_name = None
        for line in content.splitlines():
            if line.startswith('"') and "@" in line:
                current_name = line.split('"')[1].split("@")[0]
                current_name = current_name.lstrip("@")
            elif line.strip().startswith("version"):
                version = line.split('"')[1]
                if current_name:
                    deps.append(
                        Dependency(
                            ecosystem=self.ecosystem,
                            name=current_name,
                            version=version,
                            is_direct=False,
                            manifest_path=str(lock_path),
                        )
                    )
                    current_name = None
        return deps


def _clean_version(version: str) -> str:
    return version.lstrip("^~>=<! ").split(" ")[0]
