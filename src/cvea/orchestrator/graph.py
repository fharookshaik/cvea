from __future__ import annotations

from functools import partial
from typing import Any

from langgraph.graph import END, StateGraph

from cvea.config import Config
from cvea.llm.provider import LLMProvider
from cvea.orchestrator.nodes import (
    code_context_node,
    export_node,
    fix_loop_node,
    fix_node,
    lookup_node,
    report_node,
    scan_node,
    should_retry,
    test_node,
)
from cvea.orchestrator.state import AgentState
from cvea.sandbox.runner import SandboxRunner


async def _scan_wrapper(state: AgentState) -> dict:
    return await scan_node(state)


async def _lookup_wrapper(state: AgentState, osv_client: Any, nvd_client: Any | None) -> dict:
    return await lookup_node(state, osv_client, nvd_client)


async def _code_context_wrapper(state: AgentState) -> dict:
    return await code_context_node(state)


async def _fix_wrapper(state: AgentState, llm: LLMProvider | None) -> dict:
    return await fix_node(state, llm)


async def _test_wrapper(state: AgentState, config: Config, sandbox_runner: SandboxRunner) -> dict:
    return await test_node(state, config, sandbox_runner)


async def _fix_loop_wrapper(state: AgentState, llm: LLMProvider | None, max_attempts: int) -> dict:
    return await fix_loop_node(state, llm, max_attempts)


async def _report_wrapper(state: AgentState, llm: LLMProvider | None) -> dict:
    return await report_node(state, llm)


async def _export_wrapper(state: AgentState, output_dir: str) -> dict:
    return await export_node(state, output_dir)


def build_graph(
    config: Config,
    osv_client: Any,
    nvd_client: Any | None = None,
) -> Any:
    llm = LLMProvider(config.llm) if config.llm.provider else None
    sandbox_runner = SandboxRunner(config.testing.docker) if config.testing.enabled else None

    graph = StateGraph(AgentState)

    graph.add_node("scan", _scan_wrapper)
    graph.add_node("lookup", partial(_lookup_wrapper, osv_client=osv_client, nvd_client=nvd_client))
    graph.add_node("code_context", _code_context_wrapper)
    graph.add_node("fix", partial(_fix_wrapper, llm=llm))

    if config.testing.enabled and sandbox_runner:
        graph.add_node("test", partial(_test_wrapper, config=config, sandbox_runner=sandbox_runner))
        graph.add_node(
            "fix_loop",
            partial(_fix_loop_wrapper, llm=llm, max_attempts=config.testing.max_fix_attempts),
        )

        sandbox_dir = config.testing.sandbox_output_dir or "~/Documents/cvea/sandbox_exports"
        graph.add_node(
            "export",
            partial(_export_wrapper, output_dir=sandbox_dir),
        )
        graph.add_edge("fix", "test")
        graph.add_conditional_edges(
            "test",
            should_retry,
            {"retry": "fix_loop", "done": "export"},
        )
        graph.add_edge("fix_loop", "test")
    else:
        graph.add_edge("fix", "report")

    graph.add_node("report", partial(_report_wrapper, llm=llm))

    graph.set_entry_point("scan")
    graph.add_edge("scan", "lookup")
    graph.add_edge("lookup", "code_context")
    graph.add_edge("code_context", "fix")

    if config.testing.enabled:
        graph.add_edge("export", "report")
    else:
        graph.add_edge("fix", "report")

    graph.add_edge("report", END)

    return graph.compile()
