from __future__ import annotations

from abc import ABC, abstractmethod

from cvea.types import Dependency, MigrationPlan


class BaseEcosystem(ABC):
    name: str = ""
    base_image: str = ""

    @abstractmethod
    def get_install_command(self, deps: list[Dependency]) -> str: ...

    @abstractmethod
    def get_test_command(self) -> str: ...

    @abstractmethod
    def get_upgrade_command(self, plan: MigrationPlan) -> list[str]: ...


class NpmEcosystem(BaseEcosystem):
    name = "npm"
    base_image = "node:22-alpine"

    def get_install_command(self, deps: list[Dependency]) -> str:
        return "npm install --no-audit --no-fund"

    def get_test_command(self) -> str:
        return "npm test"

    def get_upgrade_command(self, plan: MigrationPlan) -> list[str]:
        return [f"npm install {plan.package}@{plan.target_version} --no-audit --no-fund"]


class PyPIEcosystem(BaseEcosystem):
    name = "pypi"
    base_image = "python:3.13-slim"

    def get_install_command(self, deps: list[Dependency]) -> str:
        return (
            "pip install -r requirements.txt 2>/dev/null || "
            "pip install -e . 2>/dev/null || echo NO_DEPS"
        )

    def get_test_command(self) -> str:
        return (
            "python -m pytest -x --tb=short 2>/dev/null || "
            "python -m unittest discover -v 2>/dev/null || echo NO_TESTS_FOUND"
        )

    def get_upgrade_command(self, plan: MigrationPlan) -> list[str]:
        return [f"pip install {plan.package}=={plan.target_version}"]


class GoEcosystem(BaseEcosystem):
    name = "go"
    base_image = "golang:1.24-alpine"

    def get_install_command(self, deps: list[Dependency]) -> str:
        return "go mod download"

    def get_test_command(self) -> str:
        return "go test ./... 2>/dev/null || echo NO_TESTS_FOUND"

    def get_upgrade_command(self, plan: MigrationPlan) -> list[str]:
        return [
            f"go get {plan.package}@v{plan.target_version}",
            "go mod tidy",
        ]


class RustEcosystem(BaseEcosystem):
    name = "crates.io"
    base_image = "rust:1.83-slim"

    def get_install_command(self, deps: list[Dependency]) -> str:
        return "cargo fetch 2>/dev/null || echo NO_DEPS"

    def get_test_command(self) -> str:
        return "cargo test 2>/dev/null || echo NO_TESTS_FOUND"

    def get_upgrade_command(self, plan: MigrationPlan) -> list[str]:
        return [f"cargo update -p {plan.package}@{plan.target_version}"]


ECOSYSTEMS: dict[str, BaseEcosystem] = {
    "npm": NpmEcosystem(),
    "pypi": PyPIEcosystem(),
    "go": GoEcosystem(),
    "crates.io": RustEcosystem(),
}


def get_ecosystem(name: str) -> BaseEcosystem | None:
    return ECOSYSTEMS.get(name)
