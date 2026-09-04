"""JSON-RPC 2.0 Protocol schemas for Model Context Protocol (MCP)."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class MCPMethod(str, Enum):
    INITIALIZE = "initialize"
    PING = "ping"
    TOOLS_LIST = "tools/list"
    TOOLS_CALL = "tools/call"
    RESOURCES_LIST = "resources/list"
    RESOURCES_READ = "resources/read"
    PROMPTS_LIST = "prompts/list"
    PROMPTS_GET = "prompts/get"


class JSONRPCRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: str | int
    method: str
    params: dict[str, Any] | None = None


class JSONRPCResponse(BaseModel):
    jsonrpc: str = "2.0"
    id: str | int
    result: dict[str, Any] | None = None
    error: dict[str, Any] | None = None


class MCPToolInputSchema(BaseModel):
    type: str = "object"
    properties: dict[str, Any] = Field(default_factory=dict)
    required: list[str] = Field(default_factory=list)


class MCPToolDefinition(BaseModel):
    name: str
    description: str | None = ""
    inputSchema: MCPToolInputSchema = Field(default_factory=MCPToolInputSchema)


class MCPResourceDefinition(BaseModel):
    uri: str
    name: str
    description: str | None = None
    mimeType: str | None = None


class MCPServerConfig(BaseModel):
    name: str
    command: str | None = None
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    transport: str = "stdio"  # stdio or sse
    url: str | None = None  # for sse transport
    enabled: bool = True
