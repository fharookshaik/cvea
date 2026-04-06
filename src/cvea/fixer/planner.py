from __future__ import annotations

import logging

from cvea.llm.prompts import FIX_AGENT_PROMPT
from cvea.llm.provider import LLMProvider
from cvea.types import MigrationPlan, Vulnerability

logger = logging.getLogger(__name__)


def plan_migrations(
    vulns: list[Vulnerability],
    code_context: dict[str, str],
    ecosystem: str,
    llm: LLMProvider | None = None,
) -> list[MigrationPlan]:
    pkg_vulns: dict[str, list[Vulnerability]] = {}

    for vuln in vulns:
        if not vuln.fixed_version:
            continue

        key = f"{vuln.ecosystem}:{vuln.affected_package}:{vuln.affected_version}"
        pkg_vulns.setdefault(key, []).append(vuln)

    plans: list[MigrationPlan] = []

    for key, pvulns in pkg_vulns.items():
        fixed_versions = [v.fixed_version for v in pvulns if v.fixed_version]
        target = _highest_version(fixed_versions)
        if not target:
            continue

        pkg = pvulns[0].affected_package
        current = pvulns[0].affected_version
        vuln_ids = ", ".join(v.id for v in pvulns)

        steps = [f"Update {pkg} from {current} to {target}"]
        breaking_changes: list[str] = []

        if llm:
            try:
                prompt = (
                    f"Package: {pkg}\nCurrent version: {current}\n"
                    f"Target version: {target}\nVulnerabilities: {vuln_ids}\n\n"
                    "Provide:\n1. Step-by-step migration instructions\n"
                    "2. Known breaking changes\n"
                    "3. Any additional configuration changes needed"
                )
                response = llm.generate_sync(prompt, FIX_AGENT_PROMPT)
                if response:
                    steps = _parse_llm_steps(response)
            except Exception as e:
                logger.warning(f"LLM call failed for {pkg}: {e}")
                steps = [f"Update {pkg} from {current} to {target}"]

        ctx_key = f"{ecosystem}:{pkg}"
        notes = code_context.get(ctx_key, "")

        plans.append(
            MigrationPlan(
                package=pkg,
                current_version=current,
                target_version=target,
                steps=steps,
                breaking_changes=breaking_changes,
                is_safe=True,
                notes=f"Fixes {vuln_ids}\n\n{notes}" if notes else f"Fixes {vuln_ids}",
            )
        )

    return plans


def _highest_version(versions: list[str]) -> str | None:
    from packaging.version import InvalidVersion, Version

    valid: list[tuple[Version, str]] = []
    for v in versions:
        try:
            valid.append((Version(v), v))
        except InvalidVersion:
            continue

    if not valid:
        return None

    valid.sort(key=lambda x: x[0])
    return valid[-1][1]


def _parse_llm_steps(response: str) -> list[str]:
    steps: list[str] = []
    lines = response.splitlines()

    in_code_block = False
    for line in lines:
        stripped = line.strip()

        if stripped.startswith("```"):
            in_code_block = not in_code_block
            continue

        if in_code_block:
            continue

        if stripped.startswith("#"):
            continue

        if stripped.startswith("##"):
            continue

        if "```" in stripped:
            continue

        if stripped.startswith("1.") or stripped.startswith("2.") or stripped.startswith("3."):
            step = stripped[2:].strip()
            if step:
                steps.append(step)
        elif stripped.startswith("- ") or stripped.startswith("* "):
            step = stripped[2:].strip()
            if step:
                steps.append(step)
        elif stripped and len(stripped) > 10 and not stripped.startswith("["):
            steps.append(stripped)

    if len(steps) > 20:
        steps = steps[:20]

    if not steps:
        steps = [f"See LLM response for details ({len(response)} chars)"]

    return steps
