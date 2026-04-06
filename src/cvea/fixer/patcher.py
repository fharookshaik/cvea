from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from cvea.llm.provider import LLMProvider


@dataclass
class CodePatch:
    file: str
    line: int
    old_code: str
    new_code: str


def generate_patches(
    package: str,
    errors: list[str],
    code_context: str,
    llm: LLMProvider | None = None,
) -> list[CodePatch]:
    if not llm:
        return []

    error_summary = "\n".join(errors)
    prompt = f"""Package {package} upgrade caused test failures.
Errors:
{error_summary}

Code that uses this package:
{code_context}

Provide line-by-line patches. For each fix, output:
FILE: <path>
LINE: <number>
OLD: <current line>
NEW: <replacement>
---

End of patches."""

    response = llm.generate_sync(prompt, "You are a code fix assistant.")
    if not response:
        return []

    return _parse_patches(response)


def apply_patches(repo_path: str, patches: list[CodePatch]) -> list[str]:
    applied = []
    repo = repo_path

    for patch in patches:
        try:
            file_path = repo / patch.file
            if not file_path.exists():
                continue

            content = file_path.read_text()
            lines = content.splitlines()

            if 0 <= patch.line < len(lines):
                old_line = lines[patch.line]
                if patch.old_code.strip() in old_line or not patch.old_code.strip():
                    lines[patch.line] = patch.new_code
                    content = "\n".join(lines)
                    file_path.write_text(content)
                    applied.append(patch.file)
        except Exception:
            continue

    return applied


def _parse_patches(response: str) -> list[CodePatch]:
    patches: list[CodePatch] = []
    current: dict[str, Any] = {}

    for line in response.splitlines():
        line = line.strip()

        if line.upper().startswith("FILE:"):
            if current.get("file") and current.get("new_code"):
                patches.append(CodePatch(**current))
            current = {"file": line.split(":", 1)[1].strip()}

        elif line.upper().startswith("LINE:"):
            try:
                current["line"] = int(line.split(":", 1)[1].strip()) - 1
            except (ValueError, IndexError):
                pass

        elif line.upper().startswith("OLD:"):
            current["old_code"] = line.split(":", 1)[1].strip()

        elif line.upper().startswith("NEW:"):
            current["new_code"] = line.split(":", 1)[1].strip()

    if current.get("file") and current.get("new_code"):
        patches.append(CodePatch(**current))

    return patches
