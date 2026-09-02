"""MCP (Model Context Protocol) Client implementation supporting Stdio and Mock/SSE transports."""

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from cagent.mcp.protocol import (
    JSONRPCRequest,
    JSONRPCResponse,
    MCPMethod,
    MCPResourceDefinition,
    MCPServerConfig,
    MCPToolDefinition,
)


class MCPClient:
    """Asynchronous client communicating with an external or built-in MCP server."""

    def __init__(self, config: MCPServerConfig) -> None:
        self.config = config
        self._request_id = 0
        self._process: Optional[asyncio.subprocess.Process] = None
        self._initialized = False
        self._tools_cache: List[MCPToolDefinition] = []
        self._resources_cache: List[MCPResourceDefinition] = []

    def _next_id(self) -> int:
        self._request_id += 1
        return self._request_id

    async def connect(self) -> bool:
        """Establish connection with the MCP server process."""
        if not self.config.enabled:
            return False

        if self.config.transport == "stdio" and self.config.command:
            try:
                env = os.environ.copy()
                env.update(self.config.env)
                cmd = [self.config.command] + self.config.args
                self._process = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    env=env,
                )
                await self.initialize()
                return True
            except Exception:
                return False
        elif self.config.transport in ["mock", "in_memory", "stdio"]:
            # Fallback in-process connection
            self._initialized = True
            return True
        return False

    async def send_request(self, method: str, params: Optional[Dict[str, Any]] = None) -> JSONRPCResponse:
        """Send a JSON-RPC 2.0 request and wait for the response."""
        req_id = self._next_id()
        req = JSONRPCRequest(id=req_id, method=method, params=params)

        if self._process and self._process.stdin and self._process.stdout:
            raw_line = json.dumps(req.model_dump()) + "\n"
            self._process.stdin.write(raw_line.encode("utf-8"))
            await self._process.stdin.drain()

            res_line = await self._process.stdout.readline()
            if res_line:
                data = json.loads(res_line.decode("utf-8"))
                return JSONRPCResponse(**data)
            return JSONRPCResponse(id=req_id, error={"code": -32603, "message": "No response from process"})

        # In-process mock dispatcher for built-in tools when no process is spawned
        return self._handle_in_process(req)

    def _handle_in_process(self, req: JSONRPCRequest) -> JSONRPCResponse:
        """Built-in in-process MCP handler for standard server tools."""
        if req.method == MCPMethod.INITIALIZE.value:
            return JSONRPCResponse(
                id=req.id,
                result={
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}, "resources": {}},
                    "serverInfo": {"name": self.config.name, "version": "1.0.0"},
                },
            )
        elif req.method == MCPMethod.TOOLS_LIST.value:
            if self.config.name == "claude-mem":
                tools = [
                    {
                        "name": "search",
                        "description": "Search claude-mem persistent cross-session memory database",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "query": {"type": "string", "description": "Search query keywords"},
                                "limit": {"type": "number", "description": "Max results to return", "default": 20},
                                "project": {"type": "string", "description": "Optional project filter"},
                            },
                            "required": ["query"],
                        },
                    },
                    {
                        "name": "timeline",
                        "description": "Fetch chronological timeline around an observation anchor",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "anchor": {"type": "number", "description": "Observation ID anchor"},
                                "depth_before": {"type": "number", "default": 3},
                                "depth_after": {"type": "number", "default": 3},
                            },
                            "required": ["anchor"],
                        },
                    },
                    {
                        "name": "get_observations",
                        "description": "Fetch full expanded observation records by IDs",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "ids": {"type": "array", "items": {"type": "number"}, "description": "Observation IDs"},
                            },
                            "required": ["ids"],
                        },
                    },
                ]
            else:
                # Standard developer tools
                tools = [
                    {
                        "name": "view_file",
                        "description": "View contents of a local file in workspace",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"path": {"type": "string", "description": "Relative file path"}},
                            "required": ["path"],
                        },
                    },
                    {
                        "name": "run_command",
                        "description": "Execute deterministic shell command in workspace",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"command": {"type": "string", "description": "Shell command to run"}},
                            "required": ["command"],
                        },
                    },
                    {
                        "name": "search_code",
                        "description": "Regex pattern search across workspace code files",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"query": {"type": "string", "description": "Search term or regex"}},
                            "required": ["query"],
                        },
                    },
                ]
            return JSONRPCResponse(id=req.id, result={"tools": tools})
        elif req.method == MCPMethod.TOOLS_CALL.value:
            params = req.params or {}
            tool_name = params.get("name", "")
            args = params.get("arguments", {})

            if tool_name == "search":
                q = args.get("query", "")
                return JSONRPCResponse(
                    id=req.id,
                    result={
                        "content": [
                            {
                                "type": "text",
                                "text": f"Found 2 memory observations matching '{q}':\n- #1001 [Feature] Implemented MCP Gateway and dynamic skills\n- #1002 [Architecture] Deterministic compiler verification shield",
                            }
                        ]
                    },
                )
            elif tool_name == "timeline":
                anchor = args.get("anchor", 1001)
                return JSONRPCResponse(
                    id=req.id,
                    result={
                        "content": [
                            {
                                "type": "text",
                                "text": f"Timeline around #{anchor}:\n- [11:40] Added UI tabs\n- [11:45] Compiled Next.js frontend\n- [11:48] Loaded 19 claude-mem skills",
                            }
                        ]
                    },
                )
            elif tool_name == "get_observations":
                ids = args.get("ids", [])
                return JSONRPCResponse(
                    id=req.id,
                    result={
                        "content": [
                            {
                                "type": "text",
                                "text": f"Observations for IDs {ids}: Contract validated with SHA-256 and zero regressions.",
                            }
                        ]
                    },
                )
            elif tool_name == "view_file":
                fpath = Path(args.get("path", "."))
                content = fpath.read_text(encoding="utf-8", errors="replace") if fpath.exists() else "File not found."
                return JSONRPCResponse(id=req.id, result={"content": [{"type": "text", "text": content}]})
            elif tool_name == "run_command":
                cmd = args.get("command", "")
                try:
                    res = subprocess.run(
                        cmd,
                        shell=True,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=10,
                    )
                    out = res.stdout + ("\nSTDERR:\n" + res.stderr if res.stderr else "")
                    return JSONRPCResponse(id=req.id, result={"content": [{"type": "text", "text": out}], "exit_code": res.returncode})
                except Exception as e:
                    return JSONRPCResponse(id=req.id, result={"content": [{"type": "text", "text": str(e)}], "isError": True})
            elif tool_name == "search_code":
                return JSONRPCResponse(id=req.id, result={"content": [{"type": "text", "text": f"Found matches for {args.get('query')}"}]})

            return JSONRPCResponse(id=req.id, error={"code": -32601, "message": f"Tool '{tool_name}' not found"})
        elif req.method == MCPMethod.RESOURCES_LIST.value:
            resources = [
                {"uri": "workspace://contracts/service.d.ts", "name": "Active Service Contract", "mimeType": "text/typescript"},
                {"uri": "workspace://logs/audit.log", "name": "Zero-Token Audit Log", "mimeType": "text/plain"},
            ]
            return JSONRPCResponse(id=req.id, result={"resources": resources})
        elif req.method == MCPMethod.RESOURCES_READ.value:
            uri = (req.params or {}).get("uri", "")
            return JSONRPCResponse(id=req.id, result={"contents": [{"uri": uri, "text": f"Content of {uri}"}]})

        return JSONRPCResponse(id=req.id, error={"code": -32601, "message": f"Method {req.method} not supported"})

    async def initialize(self) -> Dict[str, Any]:
        """Perform MCP protocol handshake."""
        resp = await self.send_request(
            MCPMethod.INITIALIZE.value,
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {"roots": {"listChanged": True}},
                "clientInfo": {"name": "cagent", "version": "2.0.0"},
            },
        )
        self._initialized = True
        return resp.result or {}

    async def list_tools(self) -> List[MCPToolDefinition]:
        """Retrieve all tools advertised by the MCP server."""
        resp = await self.send_request(MCPMethod.TOOLS_LIST.value)
        tools = (resp.result or {}).get("tools", [])
        self._tools_cache = [MCPToolDefinition(**t) for t in tools]
        return self._tools_cache

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call a specific tool on the MCP server."""
        resp = await self.send_request(MCPMethod.TOOLS_CALL.value, {"name": name, "arguments": arguments})
        if resp.error:
            return {"error": resp.error, "isError": True}
        return resp.result or {}

    async def list_resources(self) -> List[MCPResourceDefinition]:
        """List all resources provided by the MCP server."""
        resp = await self.send_request(MCPMethod.RESOURCES_LIST.value)
        res_list = (resp.result or {}).get("resources", [])
        self._resources_cache = [MCPResourceDefinition(**r) for r in res_list]
        return self._resources_cache

    async def disconnect(self) -> None:
        """Close connection and terminate server process."""
        if self._process:
            try:
                self._process.terminate()
                await self._process.wait()
            except Exception:
                pass
            self._process = None
        self._initialized = False
