from __future__ import annotations

import asyncio
import logging

from mcp.server.fastmcp import FastMCP

from cvea.config import Config, load_config
from cvea.types import MigrationPlan
from cvea.vulnerability.osv_client import OSVClient

logger = logging.getLogger(__name__)

mcp = FastMCP("cvea")


@mcp.tool()
def scan_repository(path: str, enable_testing: bool = False) -> dict:
    """Scan a repository for vulnerabilities. Returns summary of findings."""
    config = load_config()
    config.enable_testing = enable_testing

    result = asyncio.run(_run_scan(path, config))
    return {
        "repo_path": result["repo_path"],
        "dependencies_count": result["dependencies_count"],
        "vulnerabilities_count": result["vulnerabilities_count"],
        "vulnerabilities": result["vulnerabilities"],
        "migration_plans": result["migration_plans"],
    }


@mcp.tool()
def get_vulnerability(vuln_id: str) -> dict:
    """Get details for a specific vulnerability by ID (CVE, OSV, GHSA)."""
    client = OSVClient()
    result = asyncio.run(client.get_vulnerability(vuln_id))
    asyncio.run(client.close())

    if not result:
        return {"error": f"Vulnerability {vuln_id} not found"}

    return {
        "id": result.id,
        "summary": result.summary,
        "details": result.details,
        "severity": result.severity,
        "cvss_score": result.cvss_score,
        "fixed_version": result.fixed_version,
        "references": result.references,
        "aliases": result.aliases,
    }


@mcp.tool()
def find_code_usages(package: str, repo_path: str, ecosystem: str) -> dict:
    """Find all files that import or use a specific package in a repository."""
    from cvea.fixer.code_context import find_code_usages

    result = find_code_usages(package, repo_path, ecosystem)
    return {"usages": result.split("---") if result else [], "raw": result}


@mcp.tool()
def get_migration_plan(package: str, current_version: str, target_version: str) -> dict:
    """Get migration plan between two versions of a package."""
    plan = MigrationPlan(
        package=package,
        current_version=current_version,
        target_version=target_version,
        steps=[f"Update {package} from {current_version} to {target_version}"],
    )
    return plan.model_dump()


@mcp.tool()
def apply_code_fix(repo_path: str, patches: list[dict]) -> dict:
    """Apply code patches to files in a repository."""
    from cvea.fixer.patcher import CodePatch, apply_patches

    converted_patches = [
        CodePatch(
            file=p.get("file", ""),
            line=p.get("line", 0),
            old_code=p.get("old", ""),
            new_code=p.get("new", ""),
        )
        for p in patches
    ]
    applied = apply_patches(repo_path, converted_patches)
    return {"applied": applied}


@mcp.tool()
def cleanup_containers() -> dict:
    """Clean up any lingering test containers and images."""
    try:
        import docker

        client = docker.from_env()
        containers = client.containers.list(all=True, filters={"label": "cvea=test"})
        for c in containers:
            c.remove(force=True)
        return {"cleaned": len(containers)}
    except Exception as e:
        return {"error": str(e)}


async def _run_scan(repo_path: str, config: Config) -> dict:
    from cvea.orchestrator.graph import build_graph
    from cvea.vulnerability.nvd_client import NVDClient
    from cvea.vulnerability.osv_client import OSVClient

    osv = OSVClient()
    nvd = NVDClient()

    try:
        graph = build_graph(config, osv, nvd)
        result = await graph.ainvoke(
            {
                "repo_path": repo_path,
                "ecosystem": "",
                "deps": [],
                "vulns": [],
                "plans": [],
                "test_results": {},
                "report": None,
                "code_context": {},
                "fix_attempts": 0,
                "sandbox_exports": {},
                "messages": [],
                "done": False,
            }
        )

        report = result.get("report")
        if not report:
            return {"error": "Scan failed to produce a report"}

        vulns = [
            {
                "id": v.id,
                "package": v.affected_package,
                "version": v.affected_version,
                "severity": v.severity,
                "cvss_score": v.cvss_score,
                "fixed_version": v.fixed_version,
            }
            for v in report.vulnerabilities
        ]

        plans = [
            {
                "package": p.package,
                "current": p.current_version,
                "target": p.target_version,
                "is_safe": p.is_safe,
            }
            for p in report.migration_plans
        ]

        return {
            "repo_path": report.repo_path,
            "dependencies_count": len(report.dependencies),
            "vulnerabilities_count": len(report.vulnerabilities),
            "vulnerabilities": vulns,
            "migration_plans": plans,
        }
    finally:
        await osv.close()
        await nvd.close()
