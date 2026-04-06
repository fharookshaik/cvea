from __future__ import annotations

import json
import shutil
from pathlib import Path

from cvea.types import MigrationPlan


def export_sandboxed_project(
    sandbox_path: Path,
    output_dir: Path,
    ecosystem: str,
    plan: MigrationPlan,
    dockerfile_content: str,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)

    export_name = f"{plan.package}_{plan.current_version}_to_{plan.target_version}"
    export_path = output_dir / export_name
    export_path.mkdir(parents=True, exist_ok=True)

    if sandbox_path.exists():
        for item in sandbox_path.iterdir():
            if item.name == "Dockerfile":
                continue

            dest = export_path / item.name
            if item.is_dir():
                shutil.copytree(item, dest, dirs_exist_ok=True)
            else:
                shutil.copy2(item, dest)

    (export_path / "Dockerfile").write_text(dockerfile_content)

    manifest = {
        "package": plan.package,
        "current_version": plan.current_version,
        "target_version": plan.target_version,
        "ecosystem": ecosystem,
        "migration_steps": plan.steps,
        "breaking_changes": plan.breaking_changes,
        "notes": plan.notes,
    }
    (export_path / "migration_manifest.json").write_text(json.dumps(manifest, indent=2))

    return export_path


def create_docker_compose(
    export_path: Path,
    ecosystem: str,
) -> Path:
    compose_content = """version: '3.8'

services:
  app:
    build: .
    working_dir: /app
    volumes:
      - .:/app
    command: sh -c "sleep infinity"
"""

    compose_path = export_path / "docker-compose.yml"
    compose_path.write_text(compose_content)
    return compose_path
