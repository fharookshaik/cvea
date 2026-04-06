from __future__ import annotations

from pathlib import Path


def find_code_usages(
    package: str,
    repo_path: str,
    ecosystem: str,
) -> str:
    repo = Path(repo_path)
    if not repo.exists():
        return ""

    usages = []

    if ecosystem == "pypi":
        extensions = [".py"]
    elif ecosystem == "npm":
        extensions = [".js", ".ts", ".jsx", ".tsx", ".vue"]
    elif ecosystem == "go":
        extensions = [".go"]
    elif ecosystem == "crates.io":
        extensions = [".rs"]
    else:
        extensions = [".py", ".js", ".ts", ".go", ".rs"]

    import_patterns = _get_import_patterns(package, ecosystem)

    for ext in extensions:
        for file_path in repo.rglob(f"*{ext}"):
            if _should_ignore(file_path):
                continue

            try:
                content = file_path.read_text(errors="ignore")
            except Exception:
                continue

            for pattern in import_patterns:
                if pattern.lower() in content.lower():
                    line_num = _find_line_with_pattern(content, pattern)
                    usages.append(f"{file_path}:{line_num}")
                    break

    if not usages:
        return ""

    context_lines = []
    for usage in usages[:10]:
        try:
            parts = usage.rsplit(":", 1)
            if len(parts) == 2:
                path = Path(parts[0])
                line = int(parts[1])
                try:
                    lines = path.read_text(errors="ignore").splitlines()
                    if 0 < line <= len(lines):
                        context = "\n".join(lines[max(0, line - 3) : line + 2])
                        context_lines.append(f"{usage}\n{context}\n")
                except Exception:
                    context_lines.append(usage)
        except Exception:
            context_lines.append(usage)

    return "\n---\n".join(context_lines)


def _get_import_patterns(package: str, ecosystem: str) -> list[str]:
    if ecosystem == "pypi":
        base_name = package.lower().replace("-", "_")
        return [f"import {base_name}", f"from {base_name} import", f"import {package}"]
    elif ecosystem == "npm":
        return [
            f"from '{package}'",
            f'from "{package}"',
            f"require('{package})",
            f'require("{package}")',
        ]
    elif ecosystem == "go":
        return [f'"{package}"']
    elif ecosystem == "crates.io":
        return [f"use {package}", f"extern crate {package}"]

    return [package]


def _find_line_with_pattern(content: str, pattern: str) -> int:
    lines = content.splitlines()
    pattern_lower = pattern.lower()
    for i, line in enumerate(lines, 1):
        if pattern_lower in line.lower():
            return i
    return 1


def _should_ignore(path: Path) -> bool:
    ignore_dirs = {
        ".git",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        ".pytest_cache",
        ".mypy_cache",
        "dist",
        "build",
        "target",
        ".tox",
        "venv",
    }

    for part in path.parts:
        if part in ignore_dirs:
            return True

    return False
