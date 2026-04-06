from __future__ import annotations

from pathlib import Path

import tomlkit

from cvea.scanner.base import BaseScanner
from cvea.types import Dependency


class PythonScanner(BaseScanner):
    ecosystem = "pypi"
    manifest_files = [
        "requirements.txt",
        "pyproject.toml",
        "Pipfile",
        "poetry.lock",
        "Pipfile.lock",
    ]
    lock_files = ["poetry.lock", "Pipfile.lock"]

    def detect(self, repo_path: Path) -> list[Path]:
        paths: list[Path] = []
        for name in self.manifest_files:
            paths.extend(repo_path.rglob(name))
        return paths

    def parse(self, manifest_path: Path) -> list[Dependency]:
        name = manifest_path.name
        if name == "requirements.txt":
            return self._parse_requirements(manifest_path)
        elif name == "pyproject.toml":
            return self._parse_pyproject(manifest_path)
        elif name == "Pipfile.lock":
            return self._parse_pipfile_lock(manifest_path)
        elif name == "poetry.lock":
            return self._parse_poetry_lock(manifest_path)
        elif name == "Pipfile":
            return self._parse_pipfile(manifest_path)
        return []

    def _parse_requirements(self, path: Path) -> list[Dependency]:
        deps: list[Dependency] = []
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("-"):
                continue
            dep = _parse_requirement_line(line)
            if dep:
                dep.manifest_path = str(path)
                deps.append(dep)
        return deps

    def _parse_pyproject(self, path: Path) -> list[Dependency]:
        deps: list[Dependency] = []
        data = tomlkit.parse(path.read_text())
        project = data.get("project", {})

        for req in project.get("dependencies", []):
            dep = _parse_requirement_line(req)
            if dep:
                dep.manifest_path = str(path)
                deps.append(dep)

        optional = project.get("optional-dependencies", {})
        for group_deps in optional.values():
            for req in group_deps:
                dep = _parse_requirement_line(req)
                if dep:
                    dep.manifest_path = str(path)
                    deps.append(dep)

        poetry_section = data.get("tool", {}).get("poetry", {})
        for section in ["dependencies", "dev-dependencies"]:
            for name, spec in poetry_section.get(section, {}).items():
                if name == "python":
                    continue
                version = _clean_version(str(spec))
                deps.append(
                    Dependency(
                        ecosystem=self.ecosystem,
                        name=name,
                        version=version,
                        is_direct=True,
                        manifest_path=str(path),
                    )
                )
        return deps

    def _parse_pipfile_lock(self, path: Path) -> list[Dependency]:
        import json

        deps: list[Dependency] = []
        data = json.loads(path.read_text())
        for section in ["default", "develop"]:
            for name, info in data.get(section, {}).items():
                version = info.get("version", "").lstrip("=")
                deps.append(
                    Dependency(
                        ecosystem=self.ecosystem,
                        name=name,
                        version=version,
                        is_direct=False,
                        manifest_path=str(path),
                    )
                )
        return deps

    def _parse_poetry_lock(self, path: Path) -> list[Dependency]:
        deps: list[Dependency] = []
        data = tomlkit.parse(path.read_text())
        for pkg in data.get("package", []):
            name = pkg.get("name", "")
            version = pkg.get("version", "0.0.0")
            deps.append(
                Dependency(
                    ecosystem=self.ecosystem,
                    name=name,
                    version=version,
                    is_direct=False,
                    manifest_path=str(path),
                )
            )
        return deps

    def _parse_pipfile(self, path: Path) -> list[Dependency]:
        deps: list[Dependency] = []
        data = tomlkit.parse(path.read_text())
        for section in ["packages", "dev-packages"]:
            for name, spec in data.get(section, {}).items():
                version = _clean_version(str(spec))
                deps.append(
                    Dependency(
                        ecosystem=self.ecosystem,
                        name=name,
                        version=version,
                        is_direct=True,
                        manifest_path=str(path),
                    )
                )
        return deps


def _parse_requirement_line(line: str) -> Dependency | None:
    import re

    match = re.match(r"^([a-zA-Z0-9_.-]+)\s*([><=!~]+\s*[^\s;#]+)?", line.strip())
    if not match:
        return None

    name = match.group(1)
    version_spec = match.group(2) or ""
    version = _clean_version(version_spec)

    return Dependency(
        ecosystem="pypi",
        name=name,
        version=version,
        is_direct=True,
    )


def _clean_version(spec: str) -> str:
    spec = spec.strip().lstrip("=<>!~^ ")
    if "," in spec:
        spec = spec.split(",")[0].strip().lstrip("=<>!~^ ")
    return spec or "0.0.0"
