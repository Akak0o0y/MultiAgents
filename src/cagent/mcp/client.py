"""MCP (Model Context Protocol) Client implementation supporting Stdio and Mock/SSE transports."""

import asyncio
import json
import os
import subprocess
from pathlib import Path
from typing import Any

from cagent.mcp.protocol import (
    JSONRPCRequest,
    JSONRPCResponse,
    MCPMethod,
    MCPResourceDefinition,
    MCPServerConfig,
    MCPToolDefinition,
)


def _memory_workspace(args: dict[str, Any]) -> Path:
    """Workspace whose episodic memory a claude-mem tool call should read."""
    return Path(str(args.get("workspace") or args.get("project") or "."))


def _load_workspace_memories(args: dict[str, Any]) -> list[dict[str, Any]]:
    """Load stored episodic memories, oldest first."""
    from cagent.skills.claude_mem import ClaudeMemSkill

    return ClaudeMemSkill().load_memories(_memory_workspace(args))


def _search_memories(query: str, args: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    """Token-overlap search across stored memories."""
    from cagent.skills.claude_mem import ClaudeMemSkill

    return ClaudeMemSkill().search_memories(query, _memory_workspace(args), limit=limit)


def _format_memory(index: int, memory: dict[str, Any], full: bool = False) -> str:
    """Render one memory entry as a single readable line."""
    task = str(memory.get("task", "")).replace("\n", " ")
    learnings = str(memory.get("learnings", "")).replace("\n", " ")
    outcome = str(memory.get("outcome", "unknown")).upper()
    if not full:
        task = task[:80]
        learnings = learnings[:120]
    return f"- #{index} [{outcome}] {task} :: {learnings}"


class MCPClient:
    """Asynchronous client communicating with an external or built-in MCP server."""

    def __init__(self, config: MCPServerConfig) -> None:
        self.config = config
        self._request_id = 0
        self._process: asyncio.subprocess.Process | None = None
        self._initialized = False
        self._tools_cache: list[MCPToolDefinition] = []
        self._resources_cache: list[MCPResourceDefinition] = []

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

    async def send_request(self, method: str, params: dict[str, Any] | None = None) -> JSONRPCResponse:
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

            # The three claude-mem tools query the real episodic memory store.
            # They previously returned fixed placeholder text while being presented
            # in the dashboard as a live memory database.
            if tool_name == "search":
                q = args.get("query", "")
                limit = int(args.get("limit") or 20)
                memories = _load_workspace_memories(args)
                matches = _search_memories(q, args, limit)
                if not matches:
                    text = f"No stored memories matched '{q}' ({len(memories)} entries indexed)."
                else:
                    lines = [f"Found {len(matches)} memory entries matching '{q}':"]
                    lines.extend(_format_memory(i, m) for i, m in enumerate(matches))
                    text = "\n".join(lines)
                return JSONRPCResponse(id=req.id, result={"content": [{"type": "text", "text": text}]})
            elif tool_name == "timeline":
                memories = _load_workspace_memories(args)
                anchor = int(args.get("anchor") or 0)
                before = int(args.get("depth_before") or 3)
                after = int(args.get("depth_after") or 3)
                if not memories:
                    text = "No stored memories in this workspace yet."
                else:
                    anchor = max(0, min(anchor, len(memories) - 1))
                    start = max(0, anchor - before)
                    end = min(len(memories), anchor + after + 1)
                    window = memories[start:end]
                    lines = [
                        f"Timeline around entry #{anchor} "
                        f"(showing {start}-{end - 1} of {len(memories)}):"
                    ]
                    lines.extend(_format_memory(start + i, m) for i, m in enumerate(window))
                    text = "\n".join(lines)
                return JSONRPCResponse(id=req.id, result={"content": [{"type": "text", "text": text}]})
            elif tool_name == "get_observations":
                memories = _load_workspace_memories(args)
                ids = args.get("ids", []) or []
                selected = [(int(i), memories[int(i)]) for i in ids if 0 <= int(i) < len(memories)]
                if not selected:
                    text = f"No memory entries found for ids {ids} ({len(memories)} indexed)."
                else:
                    text = "\n".join(_format_memory(i, m, full=True) for i, m in selected)
                return JSONRPCResponse(id=req.id, result={"content": [{"type": "text", "text": text}]})
            elif tool_name == "view_file":
                fpath = Path(args.get("path", "."))
                content = fpath.read_text(encoding="utf-8", errors="replace") if fpath.exists() else "File not found."
                return JSONRPCResponse(id=req.id, result={"content": [{"type": "text", "text": content}]})
            elif tool_name == "run_command":
                cmd = args.get("command", "")
                # Arbitrary shell execution is opt-in. This tool is reachable from
                # POST /api/mcp/tools/call, which has no authentication, so it stays
                # off unless an operator explicitly turns it on.
                if os.getenv("CAGENT_ENABLE_SHELL_TOOL", "").strip().lower() not in {
                    "1",
                    "true",
                    "yes",
                    "on",
                }:
                    return JSONRPCResponse(
                        id=req.id,
                        result={
                            "content": [
                                {
                                    "type": "text",
                                    "text": (
                                        "run_command is disabled. Set "
                                        "CAGENT_ENABLE_SHELL_TOOL=1 to allow shell "
                                        "execution through the MCP gateway."
                                    ),
                                }
                            ],
                            "isError": True,
                        },
                    )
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

    async def initialize(self) -> dict[str, Any]:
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

    async def list_tools(self) -> list[MCPToolDefinition]:
        """Retrieve all tools advertised by the MCP server."""
        resp = await self.send_request(MCPMethod.TOOLS_LIST.value)
        tools = (resp.result or {}).get("tools", [])
        self._tools_cache = [MCPToolDefinition(**t) for t in tools]
        return self._tools_cache

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Call a specific tool on the MCP server."""
        resp = await self.send_request(MCPMethod.TOOLS_CALL.value, {"name": name, "arguments": arguments})
        if resp.error:
            return {"error": resp.error, "isError": True}
        return resp.result or {}

    async def list_resources(self) -> list[MCPResourceDefinition]:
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
