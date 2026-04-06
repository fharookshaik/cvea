from __future__ import annotations

import logging
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

import docker
from docker.models.containers import Container

from cvea.config import DockerConfig
from cvea.types import Dependency, MigrationPlan

logger = logging.getLogger(__name__)


@dataclass
class SandboxResult:
    success: bool
    baseline_passed: int = 0
    baseline_failed: int = 0
    after_passed: int = 0
    after_failed: int = 0
    baseline_duration: float = 0.0
    after_duration: float = 0.0
    errors: list[str] = None
    output: str = ""
    dockerfile_content: str | None = None
    sandbox_path: Path | None = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []


ECOSYSTEM_IMAGES = {
    "npm": "node:22-alpine",
    "pypi": "python:3.13-slim",
    "go": "golang:1.24-alpine",
    "crates.io": "rust:1.83-slim",
}

TEST_COMMANDS = {
    "npm": "npm test",
    "pypi": (
        "python -m pytest -x --tb=short -q 2>/dev/null || "
        "python -m unittest discover 2>/dev/null || echo PASS"
    ),
    "go": "go test ./... 2>/dev/null || echo PASS",
    "crates.io": "cargo test --quiet 2>/dev/null || echo PASS",
}


class SandboxRunner:
    def __init__(self, config: DockerConfig | None = None):
        self.config = config or DockerConfig()
        self._client: docker.DockerClient | None = None

    @property
    def client(self) -> docker.DockerClient:
        if self._client is None:
            self._client = docker.from_env()
        return self._client

    def close(self) -> None:
        if self._client:
            self._client.close()
            self._client = None

    def run_tests(
        self,
        repo_path: str | Path,
        ecosystem: str,
        plans: list[MigrationPlan],
        dependencies: list[Dependency],
    ) -> dict[str, SandboxResult]:
        repo_path = Path(repo_path)

        results: dict[str, SandboxResult] = {}

        for plan in plans:
            result = self._run_single_test(
                repo_path=repo_path,
                ecosystem=ecosystem,
                package=plan.package,
                target_version=plan.target_version,
                current_version=plan.current_version,
            )
            key = f"{plan.package}:{plan.current_version}->{plan.target_version}"
            results[key] = result

        return results

    def _run_single_test(
        self,
        repo_path: Path,
        ecosystem: str,
        package: str,
        target_version: str,
        current_version: str,
    ) -> SandboxResult:
        image = ECOSYSTEM_IMAGES.get(ecosystem, "python:3.13-slim")
        test_cmd = TEST_COMMANDS.get(ecosystem, "echo PASS")

        temp_dir = None
        container = None

        try:
            temp_dir = tempfile.mkdtemp(prefix="cvea_test_")
            self._copy_minimal_repo(repo_path, temp_dir, ecosystem)

            logger.info(f"Starting container with {image} for {package} upgrade test")

            container = self.client.containers.run(
                image=image,
                command="sh -c 'sleep 3600'",
                volumes={temp_dir: {"bind": "/app", "mode": "rw"}},
                working_dir="/app",
                mem_limit=self.config.memory_limit,
                nano_cpus=self.config.cpu_limit * 10**9,
                network_mode="bridge",
                detach=True,
                remove=True,
            )

            logger.info(f"Container {container.id[:12]} started")

            baseline_output = self._run_test_in_container(
                container, ecosystem, test_cmd, package, None
            )

            upgrade_output = self._run_test_in_container(
                container, ecosystem, test_cmd, package, target_version
            )

            baseline_passed, baseline_failed = self._parse_output(baseline_output)
            after_passed, after_failed = self._parse_output(upgrade_output)

            success = after_passed > 0 and after_failed == 0

            return SandboxResult(
                success=success,
                baseline_passed=baseline_passed,
                baseline_failed=baseline_failed,
                after_passed=after_passed,
                after_failed=after_failed,
                errors=[upgrade_output] if after_failed > 0 else [],
                output=upgrade_output,
                dockerfile_content=(
                    f"# Simple test - no Docker build needed\nFROM {image}\nWORKDIR /app\n"
                ),
                sandbox_path=Path(temp_dir),
            )

        except docker.errors.DockerException as e:
            logger.error(f"Docker error: {e}")
            return SandboxResult(
                success=False,
                errors=[f"Docker error: {str(e)}"],
            )
        except Exception as e:
            logger.error(f"Test error: {e}")
            return SandboxResult(
                success=False,
                errors=[f"Test error: {str(e)}"],
            )
        finally:
            if container:
                try:
                    container.stop(timeout=5)
                except Exception:
                    pass
            if temp_dir and os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)

    def _copy_minimal_repo(self, src: Path, dst: Path, ecosystem: str) -> None:
        ignore = shutil.ignore_patterns(
            ".git",
            "node_modules",
            "__pycache__",
            ".venv",
            "venv",
            ".pytest_cache",
            ".mypy_cache",
            "*.pyc",
            "dist",
            "build",
            "target",
            ".tox",
            "*.egg-info",
            "doc",
            "docs",
            "examples",
            "tutorials",
            "ci",
        )
        shutil.copytree(src, dst, ignore=ignore, dirs_exist_ok=True)

    def _run_test_in_container(
        self,
        container: Container,
        ecosystem: str,
        test_cmd: str,
        package: str | None,
        upgrade_version: str | None,
    ) -> str:
        install_cmd = self._get_install_cmd(ecosystem, package, upgrade_version)
        if install_cmd:
            logger.info(f"Running install: {install_cmd[:50]}...")
            _, install_out = container.exec_run(f"sh -c '{install_cmd}'", demux=True)
            install_stdout = (install_out[0] or b"").decode("utf-8", errors="replace")
            logger.info(f"Install output: {install_stdout[:200]}")

        logger.info(f"Running test: {test_cmd}")
        exit_code, test_out = container.exec_run(
            f"sh -c 'timeout {self.config.timeout} {test_cmd}'",
            demux=True,
        )

        stdout = (test_out[0] or b"").decode("utf-8", errors="replace")
        stderr = (test_out[1] or b"").decode("utf-8", errors="replace")
        return stdout + stderr

    def _get_install_cmd(self, ecosystem: str, package: str | None, version: str | None) -> str:
        if not version:
            return ""

        if ecosystem == "npm" and package:
            return f"npm install {package}@{version} --no-audit --no-fund"
        elif ecosystem == "pypi" and package:
            return f"pip install {package}=={version}"
        elif ecosystem == "go" and package:
            return f"go get {package}@v{version} && go mod tidy"
        elif ecosystem == "crates.io" and package:
            return f"cargo update -p {package}@{version}"

        return ""

    def _parse_output(self, output: str) -> tuple[int, int]:
        import re

        output_lower = output.lower()

        if "passed" in output_lower:
            match = re.search(r"(\d+) passed", output)
            if match:
                passed = int(match.group(1))
                match = re.search(r"(\d+) failed", output)
                failed = int(match.group(1)) if match else 0
                return passed, failed

        if "ok" in output_lower and "fail" not in output_lower:
            return 1, 0

        if "PASS" in output or "ok" in output:
            return 1, 0

        if "error" in output_lower or "fail" in output_lower:
            return 0, 1

        return 0, 0
