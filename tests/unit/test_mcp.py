"""Unit tests for Model Context Protocol (MCP) subsystem."""

import pytest

from cagent.mcp.client import MCPClient
from cagent.mcp.manager import MCPManager
from cagent.mcp.protocol import MCPServerConfig


@pytest.mark.asyncio
async def test_mcp_client_initialization_and_tools():
    """Verify in-process MCP client connects, initializes, and lists tools."""
    config = MCPServerConfig(
        name="test-server",
        transport="in_memory",
        enabled=True,
    )
    client = MCPClient(config)
    connected = await client.connect()
    assert connected is True

    init_res = await client.initialize()
    assert init_res.get("protocolVersion") == "2024-11-05"

    tools = await client.list_tools()
    assert len(tools) >= 3
    tool_names = [t.name for t in tools]
    assert "view_file" in tool_names
    assert "run_command" in tool_names


@pytest.mark.asyncio
async def test_mcp_tool_execution(monkeypatch):
    """Verify tool execution via MCP client when the shell tool is enabled."""
    monkeypatch.setenv("CAGENT_ENABLE_SHELL_TOOL", "1")
    config = MCPServerConfig(name="test-server", transport="in_memory", enabled=True)
    client = MCPClient(config)
    await client.connect()

    res = await client.call_tool("run_command", {"command": "echo 'MCP Tool Success'"})
    assert res.get("exit_code") == 0
    assert "MCP Tool Success" in res.get("content", [{}])[0].get("text", "")


@pytest.mark.asyncio
async def test_run_command_is_disabled_by_default(monkeypatch):
    """Arbitrary shell execution stays off unless explicitly enabled.

    run_command is reachable from the unauthenticated POST /api/mcp/tools/call,
    so the default must refuse rather than execute.
    """
    monkeypatch.delenv("CAGENT_ENABLE_SHELL_TOOL", raising=False)
    client = MCPClient(MCPServerConfig(name="test-server", transport="in_memory", enabled=True))
    await client.connect()

    res = await client.call_tool("run_command", {"command": "echo should-not-run"})
    assert res.get("isError") is True
    assert "CAGENT_ENABLE_SHELL_TOOL" in res["content"][0]["text"]
    assert "should-not-run" not in res["content"][0]["text"]


@pytest.mark.asyncio
async def test_claude_mem_tools_read_real_memory(tmp_path):
    """The claude-mem MCP tools query the episodic store, not a fixed string.

    They previously returned hardcoded text referencing an invented observation
    while the dashboard presented them as a live memory database.
    """
    from cagent.skills.claude_mem import ClaudeMemSkill

    ClaudeMemSkill().save_memory(
        tmp_path,
        {
            "task": "Implement rate limiter with sliding window",
            "outcome": "success",
            "learnings": "Sliding window needs a monotonic clock.",
        },
    )

    client = MCPClient(MCPServerConfig(name="claude-mem", transport="in_memory", enabled=True))
    await client.connect()

    found = await client.call_tool("search", {"query": "rate limiter", "workspace": str(tmp_path)})
    text = found["content"][0]["text"]
    assert "sliding window" in text.lower()
    assert "#1001" not in text  # the old hardcoded placeholder

    missing = await client.call_tool("search", {"query": "zzz-no-such-topic", "workspace": str(tmp_path)})
    assert "No stored memories matched" in missing["content"][0]["text"]

    observations = await client.call_tool("get_observations", {"ids": [0], "workspace": str(tmp_path)})
    assert "monotonic clock" in observations["content"][0]["text"]


@pytest.mark.asyncio
async def test_mcp_manager_aggregation():
    """Verify MCPManager discovers and executes tools across registered servers."""
    mgr = MCPManager.get_instance()
    servers = mgr.list_servers()
    assert len(servers) >= 2

    tools = await mgr.get_all_tools()
    assert len(tools) >= 6

    call_res = await mgr.execute_tool("workspace-fs", "view_file", {"path": "pyproject.toml"})
    assert "content" in call_res
