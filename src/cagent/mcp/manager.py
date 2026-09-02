"""MCP Server Lifecycle and Dynamic Tool Aggregation Manager."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from cagent.mcp.client import MCPClient
from cagent.mcp.protocol import MCPServerConfig, MCPToolDefinition


class MCPManager:
    """Singleton manager managing multiple MCP servers, tool discovery, and routing."""

    _instance: Optional["MCPManager"] = None

    def __init__(self, config_file: Optional[str] = None) -> None:
        self.config_file = config_file or "mcp_config.json"
        self._servers: Dict[str, MCPServerConfig] = {}
        self._clients: Dict[str, MCPClient] = {}
        self._load_default_servers()

    @classmethod
    def get_instance(cls, config_file: Optional[str] = None) -> "MCPManager":
        """Singleton accessor."""
        if cls._instance is None:
            cls._instance = MCPManager(config_file)
        return cls._instance

    def _load_default_servers(self) -> None:
        """Register built-in default MCP server profiles."""
        # 1. Local Workspace Filesystem MCP Server
        self.register_server(
            MCPServerConfig(
                name="workspace-fs",
                command=None,
                args=[],
                transport="in_memory",
                enabled=True,
            )
        )
        # 2. GitHub Developer Tools MCP Server
        self.register_server(
            MCPServerConfig(
                name="github-agent",
                command=None,
                args=[],
                transport="in_memory",
                enabled=True,
            )
        )
        # 3. claude-mem Persistent Memory MCP Server
        self.register_server(
            MCPServerConfig(
                name="claude-mem",
                command=None,
                args=[],
                transport="in_memory",
                enabled=True,
            )
        )

        # 3. Load from disk if present
        cfg_path = Path(self.config_file)
        if cfg_path.exists():
            try:
                data = json.loads(cfg_path.read_text(encoding="utf-8"))
                for name, s_cfg in data.get("mcpServers", {}).items():
                    s_cfg["name"] = name
                    self.register_server(MCPServerConfig(**s_cfg))
            except Exception:
                pass

    def register_server(self, config: MCPServerConfig) -> None:
        """Add or update an MCP server configuration."""
        self._servers[config.name] = config
        self._clients[config.name] = MCPClient(config)

    def get_server_config(self, name: str) -> Optional[MCPServerConfig]:
        """Get configuration for a specific server."""
        return self._servers.get(name)

    def list_servers(self) -> List[Dict[str, Any]]:
        """List all registered MCP servers and status."""
        return [
            {
                "name": cfg.name,
                "transport": cfg.transport,
                "command": cfg.command,
                "enabled": cfg.enabled,
                "connected": self._clients.get(cfg.name, None) is not None,
            }
            for cfg in self._servers.values()
        ]

    async def get_all_tools(self) -> List[Dict[str, Any]]:
        """Query and aggregate tools across all active MCP servers."""
        all_tools: List[Dict[str, Any]] = []
        for server_name, client in self._clients.items():
            if self._servers[server_name].enabled:
                try:
                    await client.connect()
                    tools = await client.list_tools()
                    for t in tools:
                        all_tools.append({
                            "server": server_name,
                            "name": t.name,
                            "description": t.description,
                            "inputSchema": t.inputSchema.model_dump(),
                        })
                except Exception:
                    pass
        return all_tools

    async def execute_tool(self, server_name: str, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a tool on a designated MCP server."""
        client = self._clients.get(server_name)
        if not client:
            return {"error": f"MCP server '{server_name}' not registered", "isError": True}

        await client.connect()
        return await client.call_tool(tool_name, arguments)
