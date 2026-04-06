from __future__ import annotations

from pathlib import Path

from cvea.scanner.base import BaseScanner
from cvea.types import Dependency


class GoScanner(BaseScanner):
    ecosystem = "go"
    manifest_files = ["go.mod"]
    lock_files = ["go.sum"]

    def detect(self, repo_path: Path) -> list[Path]:
        return list(repo_path.rglob("go.mod"))

    def parse(self, manifest_path: Path) -> list[Dependency]:
        deps: list[Dependency] = []
        content = manifest_path.read_text()
        in_require = False

        for line in content.splitlines():
            line = line.strip()

            if line.startswith("require ("):
                in_require = True
                continue
            if line == ")":
                in_require = False
                continue

            if line.startswith("require ") and "(" not in line:
                parts = line[len("require ") :].split()
                if len(parts) >= 2:
                    name, version = parts[0], parts[1].lstrip("v")
                    deps.append(
                        Dependency(
                            ecosystem=self.ecosystem,
                            name=name,
                            version=version,
                            is_direct=True,
                            manifest_path=str(manifest_path),
                        )
                    )
                continue

            if in_require and line and not line.startswith("//"):
                parts = line.split()
                if len(parts) >= 2:
                    name, version = parts[0], parts[1].lstrip("v")
                    deps.append(
                        Dependency(
                            ecosystem=self.ecosystem,
                            name=name,
                            version=version,
                            is_direct=True,
                            manifest_path=str(manifest_path),
                        )
                    )

        sum_path = manifest_path.parent / "go.sum"
        if sum_path.exists():
            deps.extend(self._parse_go_sum(sum_path, {d.name for d in deps}))

        return deps

    def _parse_go_sum(self, sum_path: Path, direct_deps: set[str]) -> list[Dependency]:
        deps: list[Dependency] = []
        seen: set[str] = set()

        for line in sum_path.read_text().splitlines():
            line = line.strip()
            if not line:
                continue

            parts = line.split()
            if len(parts) < 2:
                continue

            name = parts[0]
            version = parts[1].lstrip("v")

            if "/go.mod" in version:
                continue

            key = f"{name}@{version}"
            if key in seen or name in direct_deps:
                continue
            seen.add(key)

            deps.append(
                Dependency(
                    ecosystem=self.ecosystem,
                    name=name,
                    version=version,
                    is_direct=False,
                    manifest_path=str(sum_path),
                )
            )

        return deps
