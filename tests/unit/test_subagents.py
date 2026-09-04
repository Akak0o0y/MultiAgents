"""Unit tests for Hierarchical Subagents dispatcher."""

import pytest

from cagent.graph.subagents import SubagentDispatcher, SubagentType


@pytest.mark.asyncio
async def test_subagent_dispatcher_research():
    """Verify research subagent queries MCP tools and completes."""
    dispatcher = SubagentDispatcher.get_instance()
    task = await dispatcher.dispatch_subagent(
        agent_type=SubagentType.RESEARCH_AGENT,
        title="Test Research",
        goal="Discover code analysis tools",
    )

    assert task.status == "completed"
    assert task.result is not None
    assert task.result.get("tools_discovered", 0) >= 3


@pytest.mark.asyncio
async def test_subagent_dispatcher_security():
    """Verify security auditor subagent runs scan."""
    dispatcher = SubagentDispatcher.get_instance()
    task = await dispatcher.dispatch_subagent(
        agent_type=SubagentType.SECURITY_AUDITOR,
        title="Test Security Audit",
        goal="Scan repository for security issues",
        workspace="./workspace",
    )

    assert task.status in ["completed", "warning"]
    assert "findings_count" in task.result
