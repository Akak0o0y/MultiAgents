"""Unit tests for Model Context Protocol (MCP) subsystem."""

import pytest
from cagent.mcp.client import MCPClient
from cagent.mcp.manager import MCPManager
from cagent.mcp.protocol import MCPServerConfig, MCPMethod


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
async def test_mcp_tool_execution():
    """Verify tool execution via MCP client."""
    config = MCPServerConfig(name="test-server", transport="in_memory", enabled=True)
    client = MCPClient(config)
    await client.connect()

    res = await client.call_tool("run_command", {"command": "echo 'MCP Tool Success'"})
    assert res.get("exit_code") == 0
    assert "MCP Tool Success" in res.get("content", [{}])[0].get("text", "")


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
