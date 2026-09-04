"""MultiAgents Model Context Protocol (MCP) Subsystem."""

from cagent.mcp.client import MCPClient
from cagent.mcp.manager import MCPManager
from cagent.mcp.protocol import MCPResourceDefinition, MCPServerConfig, MCPToolDefinition

__all__ = ["MCPClient", "MCPManager", "MCPServerConfig", "MCPToolDefinition", "MCPResourceDefinition"]
