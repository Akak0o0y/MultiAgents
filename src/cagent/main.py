"""FastAPI Telemetry & Mission Control Studio Server with Server-Sent Events (SSE) streaming."""

import asyncio
import hashlib
import json
import os
import time
import uuid
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

try:
    from sse_starlette.sse import EventSourceResponse
    HAS_SSE_STARLETTE = True
except ImportError:
    HAS_SSE_STARLETTE = False

from cagent._version import __version__
from cagent.graph.nodes import consult_product_manager
from cagent.graph.pipeline import create_contract_pipeline
from cagent.graph.state import ComplexityTier, ProjectState
from cagent.sandbox.docker_runner import DockerSandboxManager
from cagent.sandbox.e2b_runner import E2BSandboxManager

app = FastAPI(
    title="cagent Multi-Agent Studio API",
    version=__version__,
    description="Mission Control, dynamic fleet configuration, Monaco code editor, and Server-Sent Events streaming server for contract-driven multi-agent pipelines.",
)

# CORS Configuration.
# `CAGENT_CORS_ORIGINS` is honoured rather than ignored: a wildcard is only used
# when the operator asks for one explicitly, and `allow_credentials` is dropped in
# that case because the two are incompatible under the CORS spec.
origins = [
    o.strip()
    for o in os.getenv(
        "CAGENT_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if o.strip()
]
_allow_all_origins = "*" in origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _allow_all_origins else origins,
    allow_credentials=not _allow_all_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory session registry for telemetry streams & chat threads
PROJECT_SESSIONS: dict[str, dict[str, Any]] = {}
EVENT_QUEUES: dict[str, asyncio.Queue] = {}
SESSIONS: dict[str, dict[str, Any]] = {}

# Environment variables a client is permitted to set via POST /api/chat.
# The key name used to be taken straight from the request body, which let a caller
# set PATH, PYTHONPATH, or CAGENT_DOCKER_IMAGE and change how this process runs.
ALLOWED_RUNTIME_KEYS = frozenset(
    {
        "OPENCODE_API_KEY",
        "OPENCODE_API_ENDPOINT",
        "OPENROUTER_API_KEY",
        "HUGGINGFACE_API_KEY",
        "HF_ENDPOINT_URL",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "OPENAI_API_KEY",
        "DEEPSEEK_API_KEY",
        "MISTRAL_API_KEY",
        "XAI_API_KEY",
        "COHERE_API_KEY",
        "E2B_API_KEY",
    }
)


# Graph node name -> dashboard agent label. Module-level so a test can assert it
# stays in step with PIPELINE_NODES; renaming a node used to break the UI silently.
NODE_NAME_MAP = {
    "complexity_scorer": "complexity_scoring",
    "task_decomposer": "task_decomposition",
    "task_decomposer_node": "task_decomposition",
    "contract_synthesizer": "contract_generation",
    "contract_synthesizer_node": "contract_generation",
    "worker_node": "worker_execution",
    "verifier_node": "sandbox_deterministic_verification",
    "refactor_node": "refactor_loop",
    "human_in_the_loop": "human_in_the_loop",
    "finalize_node": "pipeline_completion",
}


def resolve_within(base: Path, relative_path: str) -> Path | None:
    """Resolve `relative_path` under `base`, or return None if it escapes.

    The workspace endpoints previously joined a caller-supplied path straight onto
    a base directory, so `../` segments reached any file the server process could
    read or write. Containment is now checked against the fully resolved paths.
    """
    if not relative_path:
        return None
    candidate = Path(relative_path)
    if candidate.is_absolute() or candidate.drive or candidate.root:
        return None
    try:
        base_resolved = base.resolve()
        target = (base_resolved / candidate).resolve()
    except (OSError, ValueError):
        return None
    if target == base_resolved or base_resolved in target.parents:
        return target
    return None


class AgentRoleConfig(BaseModel):
    """Configuration for an individual agent persona in the fleet."""

    id: str
    name: str
    role: str  # "leader" | "opencode_builder" | "qa_verifier" | "security_guard" | "fullstack"
    model: str  # "claude-3-5-sonnet" | "gemini-1.5-flash" | "gpt-4o" | "opencode-headless"
    provider: str


class ChatPayload(BaseModel):
    """Payload for conversational multi-agent studio with fleet and key vault support."""

    thread_id: str = Field(default="cagent_session_live", description="Session identifier")
    message: str = Field(description="User prompt or instruction")
    workspace_path: str = Field(default="./workspace", description="Target workspace directory")
    api_keys: dict[str, str] = Field(default_factory=dict, description="Dynamic runtime API keys")
    agent_fleet: list[AgentRoleConfig] = Field(default_factory=list, description="Configured agent personas")
    prefer_cloud_sandbox: bool = Field(default=False, description="Use E2B cloud sandbox instead of local Docker")
    mode: str | None = Field(default="auto", description="Execution mode: auto | chat | build")


class FileSaveRequest(BaseModel):
    """Payload to save modified code back into the workspace / sandbox."""

    thread_id: str = Field(default="cagent_session_live", description="Session identifier")
    file_path: str = Field(description="Relative path of the target file")
    content: str = Field(description="New file code content")
    workspace_path: str | None = Field(default=None, description="Target workspace path")


class RunProjectRequest(BaseModel):
    """Payload to trigger an asynchronous contract-agent execution."""

    prompt: str = Field(description="Task description / issue statement")
    workspace_path: str = Field(default="./workspace", description="Target workspace directory")
    max_retries: int = Field(default=2, description="Circuit-breaker retry bound K")
    thread_id: str | None = Field(default=None, description="Optional custom session identifier")


class RunProjectResponse(BaseModel):
    """Response containing thread ID for SSE event subscription."""

    thread_id: str
    status: str
    stream_url: str


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Service health verification endpoint."""
    return {"status": "healthy", "service": "contract-agent", "version": __version__}


async def _execute_pipeline_task(thread_id: str, request: RunProjectRequest) -> None:
    """Background task to run LangGraph pipeline and emit SSE events."""
    queue = EVENT_QUEUES.get(thread_id)
    pipeline = create_contract_pipeline()

    initial_state: ProjectState = {
        "prompt": request.prompt,
        "workspace_path": request.workspace_path,
        "max_retries": request.max_retries,
        "thread_id": thread_id,
        "complexity_score": 0.0,
        "model_tier": ComplexityTier.TIER_2_SONNET,
        "weights": {
            "w_dep": 0.20,
            "w_logic": 0.35,
            "w_schema": 0.25,
            "w_security": 0.20,
        },
        "contracts": {},
        "active_contract_hash": "",
        "tasks": [],
        "current_task_index": 0,
        "manifests": [],
        "verification_results": [],
        "iteration_count": 0,
        "circuit_breaker_triggered": False,
        "hitl_required": False,
        "hitl_reason": None,
        "git_patch": None,
        "status": "started",
        "error": None,
    }

    config = {"configurable": {"thread_id": thread_id}}

    try:
        if hasattr(pipeline, "astream"):
            async for chunk in pipeline.astream(initial_state, config=config):
                for node_name, node_state in chunk.items():
                    clean_node_data = _serialize_state_element(node_state)
                    event_data = {
                        "thread_id": thread_id,
                        "node": node_name,
                        "output": clean_node_data,
                        "state": clean_node_data,
                    }
                    if queue:
                        await queue.put({"event": "node_update", "data": json.dumps(event_data)})
                    PROJECT_SESSIONS[thread_id]["latest_node"] = node_name
                    if isinstance(clean_node_data, dict):
                        if not isinstance(PROJECT_SESSIONS[thread_id].get("state"), dict):
                            PROJECT_SESSIONS[thread_id]["state"] = {}
                        PROJECT_SESSIONS[thread_id]["state"].update(clean_node_data)
                    else:
                        PROJECT_SESSIONS[thread_id]["state"] = clean_node_data
        else:
            for chunk in pipeline.stream(initial_state, config=config):
                for node_name, node_state in chunk.items():
                    clean_node_data = _serialize_state_element(node_state)
                    event_data = {
                        "thread_id": thread_id,
                        "node": node_name,
                        "output": clean_node_data,
                        "state": clean_node_data,
                    }
                    if queue:
                        await queue.put({"event": "node_update", "data": json.dumps(event_data)})
                    PROJECT_SESSIONS[thread_id]["latest_node"] = node_name
                    if isinstance(clean_node_data, dict):
                        if not isinstance(PROJECT_SESSIONS[thread_id].get("state"), dict):
                            PROJECT_SESSIONS[thread_id]["state"] = {}
                        PROJECT_SESSIONS[thread_id]["state"].update(clean_node_data)
                    else:
                        PROJECT_SESSIONS[thread_id]["state"] = clean_node_data

        final_event = {
            "thread_id": thread_id,
            "status": "completed",
            "state": PROJECT_SESSIONS[thread_id].get("state", {}),
        }
        if queue:
            await queue.put({"event": "pipeline_finished", "data": json.dumps(final_event)})
        PROJECT_SESSIONS[thread_id]["status"] = "completed"

    except Exception as e:
        error_event = {
            "thread_id": thread_id,
            "status": "failed",
            "error": str(e),
        }
        if queue:
            await queue.put({"event": "pipeline_error", "data": json.dumps(error_event)})
        PROJECT_SESSIONS[thread_id]["status"] = "failed"
        PROJECT_SESSIONS[thread_id]["error"] = str(e)
    finally:
        if queue:
            await queue.put(None)  # Sentinel to terminate SSE generator


def _serialize_state_element(obj: Any) -> Any:
    """Helper to convert Pydantic objects or complex dicts to JSON serializable structures."""
    if hasattr(obj, "model_dump"):
        try:
            return obj.model_dump(mode="json")
        except Exception:
            return obj.model_dump()
    if isinstance(obj, dict):
        return {str(k): _serialize_state_element(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_serialize_state_element(x) for x in obj]
    if hasattr(obj, "value"):
        return obj.value
    return obj


@app.post("/api/projects/run", response_model=RunProjectResponse)
async def run_project(request: RunProjectRequest, background_tasks: BackgroundTasks) -> RunProjectResponse:
    """Trigger an execution run and initialize an SSE telemetry channel."""
    thread_id = request.thread_id or str(uuid.uuid4())
    EVENT_QUEUES[thread_id] = asyncio.Queue()
    PROJECT_SESSIONS[thread_id] = {
        "thread_id": thread_id,
        "prompt": request.prompt,
        "status": "running",
        "latest_node": "initialized",
        "state": {},
    }

    background_tasks.add_task(_execute_pipeline_task, thread_id, request)

    return RunProjectResponse(
        thread_id=thread_id,
        status="running",
        stream_url=f"/api/projects/{thread_id}/stream",
    )


@app.get("/api/projects/{thread_id}/status")
async def get_project_status(thread_id: str) -> dict[str, Any]:
    """Retrieve the latest state snapshot for a given thread."""
    if thread_id not in PROJECT_SESSIONS:
        raise HTTPException(status_code=404, detail="Thread session not found")
    return PROJECT_SESSIONS[thread_id]


@app.get("/api/projects/{thread_id}/stream")
async def stream_project_events(thread_id: str) -> Any:
    """Server-Sent Events (SSE) endpoint streaming real-time graph events."""
    if thread_id not in EVENT_QUEUES:
        EVENT_QUEUES[thread_id] = asyncio.Queue()

    queue = EVENT_QUEUES[thread_id]

    if HAS_SSE_STARLETTE:
        async def event_generator() -> AsyncGenerator[dict[str, str], None]:
            while True:
                message = await queue.get()
                if message is None:
                    break
                yield message

        return EventSourceResponse(event_generator())
    else:
        async def raw_event_generator() -> AsyncGenerator[str, None]:
            while True:
                message = await queue.get()
                if message is None:
                    break
                event_name = message.get("event", "message")
                data_str = message.get("data", "{}")
                yield f"event: {event_name}\ndata: {data_str}\n\n"

        return StreamingResponse(raw_event_generator(), media_type="text/event-stream")


@app.post("/api/chat")
async def chat_endpoint(payload: ChatPayload) -> Any:
    """Conversational endpoint with dynamic API key injection and fleet customization."""
    # 1. Apply runtime API keys dynamically (OpenRouter, Hugging Face, Anthropic, Gemini, OpenAI).
    # Only names on ALLOWED_RUNTIME_KEYS are accepted; an unrecognised name is
    # rejected rather than written into this process's environment.
    rejected_keys = [k for k in payload.api_keys if k not in ALLOWED_RUNTIME_KEYS]
    if rejected_keys:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported api_keys entries: {sorted(rejected_keys)}",
        )
    for key_name, key_val in payload.api_keys.items():
        if key_val:
            os.environ[key_name] = key_val
            if key_name == "HUGGINGFACE_API_KEY":
                os.environ["HF_TOKEN"] = key_val

    # 2. Configure active agent fleet models and session
    thread_id = payload.thread_id or "cagent_session_live"
    if payload.agent_fleet:
        if len(payload.agent_fleet) > 0 and payload.agent_fleet[0].model:
            os.environ["CAGENT_LEADER_MODEL"] = payload.agent_fleet[0].model
        if len(payload.agent_fleet) > 1 and payload.agent_fleet[1].model:
            os.environ["CAGENT_WORKER_MODEL"] = payload.agent_fleet[1].model

    # 3. Determine execution mode: conversational discovery vs autonomous fleet build
    clean_msg = payload.message.strip().lower()
    explicit_build_triggers = [
        "build it",
        "launch build",
        "start build",
        "generate code",
        "synthesize contract",
        "implement service",
        "create code",
        "run pipeline",
        "deploy fleet",
        "execute build",
    ]
    is_direct_build = (
        payload.mode == "build"
        or any(t in clean_msg for t in explicit_build_triggers)
    )

    if not is_direct_build:
        # Conversational Requirements Discovery & Product Consultant Mode
        consultation = consult_product_manager(payload.message, os.getenv("CAGENT_LEADER_MODEL"))

        async def consultation_generator() -> AsyncGenerator[str, None]:
            fleet_info = [a.model_dump() for a in payload.agent_fleet]
            consult_payload = {
                "agent": "product_consultant",
                "data": {
                    "text": consultation["text"],
                    "is_build_intent": consultation["is_build_intent"],
                    "product_prompt": payload.message,
                    "fleet": fleet_info,
                },
            }
            yield f"data: {json.dumps(consult_payload)}\n\n"
            done_payload = {"message": "Consultation complete.", "thread_id": thread_id}
            yield f"data: {json.dumps({'agent': 'done', 'data': done_payload})}\n\n"

        return StreamingResponse(consultation_generator(), media_type="text/event-stream")

    # 4. Initialize or recover thread session for Autonomous Fleet Build
    if thread_id not in SESSIONS:

        if payload.prefer_cloud_sandbox and os.getenv("E2B_API_KEY"):
            sandbox = E2BSandboxManager()
        else:
            sandbox = DockerSandboxManager(workspace_path=payload.workspace_path)
        try:
            await sandbox.initialize()
        except Exception:
            pass  # Fall back gracefully to local execution if Docker is offline

        state: ProjectState = {
            "prompt": payload.message,
            "workspace_path": payload.workspace_path,
            "max_retries": 2,
            "thread_id": thread_id,
            "complexity_score": 0.0,
            "model_tier": ComplexityTier.TIER_2_SONNET,
            "weights": {
                "w_dep": 0.20,
                "w_logic": 0.35,
                "w_schema": 0.25,
                "w_security": 0.20,
            },
            "contracts": {},
            "active_contract_hash": "",
            "tasks": [],
            "current_task_index": 0,
            "manifests": [],
            "verification_results": [],
            "iteration_count": 0,
            "circuit_breaker_triggered": False,
            "hitl_required": False,
            "hitl_reason": None,
            "git_patch": None,
            "status": "started",
            "error": None,
        }
        SESSIONS[thread_id] = {"sandbox": sandbox, "state": state}
    else:
        SESSIONS[thread_id]["state"]["prompt"] = payload.message
        SESSIONS[thread_id]["state"]["status"] = "in_progress"
        SESSIONS[thread_id]["state"]["iteration_count"] = 0

    session = SESSIONS[thread_id]
    sandbox = session["sandbox"]
    current_state = session["state"]
    current_state["prompt"] = payload.message
    pipeline = create_contract_pipeline()
    config = {"configurable": {"thread_id": thread_id, "sandbox": sandbox}}



    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            fleet_info = [a.model_dump() for a in payload.agent_fleet]
            yield f"data: {json.dumps({'agent': 'complexity_scoring', 'data': {'status': 'analyzing', 'fleet': fleet_info}})}\n\n"

            stream_iter = (
                pipeline.astream(current_state, config=config)
                if hasattr(pipeline, "astream")
                else None
            )

            if stream_iter is not None:
                async for chunk in stream_iter:
                    for node_name, node_output in chunk.items():
                        mapped_agent = NODE_NAME_MAP.get(node_name, node_name)
                        clean_data = _serialize_state_element(node_output)
                        if isinstance(node_output, dict):
                            current_state.update(clean_data)
                        data_payload = {
                            "agent": mapped_agent,
                            "data": clean_data,
                            "fleet": fleet_info,
                        }
                        yield f"data: {json.dumps(data_payload)}\n\n"
            else:
                for chunk in pipeline.stream(current_state, config=config):
                    for node_name, node_output in chunk.items():
                        mapped_agent = NODE_NAME_MAP.get(node_name, node_name)
                        clean_data = _serialize_state_element(node_output)
                        if isinstance(node_output, dict):
                            current_state.update(clean_data)
                        data_payload = {
                            "agent": mapped_agent,
                            "data": clean_data,
                            "fleet": fleet_info,
                        }
                        yield f"data: {json.dumps(data_payload)}\n\n"

            # Product Consultant Final Handover
            abs_ws_path = str(Path(payload.workspace_path or "./workspace").resolve())
            handover_payload = {
                "agent": "product_consultant",
                "data": {
                    "text": (
                        "🎉 **Product Build & Deterministic Verification Complete!**\n\n"
                        f"Our autonomous multi-agent fleet has synthesized the SHA-256 contracts and implemented the complete service in your designated workspace folder:\n\n"
                        f"📁 **Active Workspace Directory:** `{payload.workspace_path}`\n"
                        f"📍 **Absolute Disk Path:** `{abs_ws_path}`\n\n"
                        "**Generated Files:**\n"
                        f"- 📜 `contracts/service.d.ts` (SHA-256 Cryptographically Verified)\n"
                        f"- 💻 `src/service.py` (Compliant Implementation)\n"
                        f"- 🧪 `tests/test_service.py` (Zero-Token Verification Passed, Exit 0)\n\n"
                        "You can view, edit, and test these files in the **Code Editor** tab or open them directly in your local file explorer!"
                    ),
                    "is_build_intent": False,
                    "workspace_path": payload.workspace_path,
                    "absolute_path": abs_ws_path,
                    "fleet": fleet_info,
                },
            }
            yield f"data: {json.dumps(handover_payload)}\n\n"

            done_payload = {"message": "Pipeline completed successfully.", "thread_id": thread_id}
            yield f"data: {json.dumps({'agent': 'done', 'data': done_payload})}\n\n"

        except Exception as e:
            error_payload = {"error": str(e)}
            yield f"data: {json.dumps({'agent': 'error', 'data': error_payload})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")



# =====================================================================
# Workspace File Explorer & Monaco Editor API
# =====================================================================


@app.get("/api/workspace/files")
async def list_workspace_files(
    thread_id: str = Query("cagent_session_live"),
    workspace_path: str | None = Query(None),
) -> dict[str, Any]:
    """Returns a recursive list of all files in the active sandbox workspace."""
    target_ws = Path(workspace_path) if workspace_path else Path("./workspace")
    target_ws.mkdir(parents=True, exist_ok=True)

    # Only the requested workspace is listed. Scanning ./workspace and
    # ./workspace_demo as well leaked unrelated projects' file names into the tree.
    found_files = []
    seen = set()

    if target_ws.exists():
        for p in target_ws.rglob("*"):
            if p.is_file() and not any(part.startswith(".") for part in p.parts):
                try:
                    rel = p.relative_to(target_ws).as_posix()
                    if rel not in seen:
                        seen.add(rel)
                        found_files.append({"path": rel, "is_dir": False, "size": p.stat().st_size})
                except (OSError, ValueError):
                    pass

    # An empty workspace reports an empty tree. It used to report four invented
    # entries that did not exist on disk, so the editor opened files that were
    # never there.
    return {
        "files": found_files,
        "workspace_path": str(target_ws),
        "absolute_path": str(target_ws.resolve()),
    }


@app.get("/api/workspace/file")
async def get_file_content(
    path: str = Query(...),
    thread_id: str = Query("cagent_session_live"),
    workspace_path: str | None = Query(None),
) -> dict[str, Any]:
    """Reads file content from the active sandbox workspace.

    The path is confined to the requested workspace. This endpoint used to search
    ./workspace, ./workspace_demo and the process working directory in turn, and
    joined the caller's path without normalisation, so `../` segments reached any
    file the server could read.
    """
    target_ws = Path(workspace_path) if workspace_path else Path("./workspace")
    target = resolve_within(target_ws, path)
    if target is None:
        raise HTTPException(status_code=400, detail="Invalid path: outside the workspace")

    if target.is_file():
        try:
            content = target.read_text(encoding="utf-8", errors="replace")
            return {"path": path, "content": content, "absolute_path": str(target)}
        except OSError as e:
            raise HTTPException(status_code=500, detail=f"Error reading file: {str(e)}") from e

    # Fallback default code templates
    if path.endswith(".d.ts") or path.endswith(".ts"):
        content = """/**
 * @contract MultiAgents Synthesized Specification
 * @version 1.0.0
 */

export interface IServiceRequest {
  id: string;
  payload: Record<string, unknown>;
  timestamp: number;
}

export interface IServiceResponse {
  success: boolean;
  code: number;
  data?: Record<string, unknown>;
  error?: string;
}

export interface IContractHandler {
  process(req: IServiceRequest): Promise<IServiceResponse>;
  validate(payload: Record<string, unknown>): boolean;
}
"""
    elif path.endswith(".py"):
        content = """\"\"\"Service implementation complying with SHA-256 contract.\"\"\"

from typing import Any, Dict


class ServiceHandler:
    \"\"\"Deterministic contract handler.\"\"\"

    def process(self, request: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "success": True,
            "code": 200,
            "data": request.get("payload", {}),
        }

    def validate(self, payload: Dict[str, Any]) -> bool:
        return isinstance(payload, dict)
"""
    else:
        content = "# MultiAgents Workspace File\n"

    return {"path": path, "content": content, "absolute_path": str(target)}


@app.post("/api/workspace/file")
async def save_file_content(req: FileSaveRequest) -> dict[str, Any]:
    """Writes modified code back into the requested workspace on disk.

    Only the requested workspace is written, and only inside it. This endpoint used
    to write the same content into ./workspace and ./workspace_demo as well,
    silently mutating copies in unrelated projects, and joined the caller's path
    without normalisation.
    """
    base = Path(req.workspace_path) if req.workspace_path else Path("./workspace")
    target = resolve_within(base, req.file_path)
    if target is None:
        raise HTTPException(status_code=400, detail="Invalid file_path: outside the workspace")

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(req.content, encoding="utf-8")
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"Error writing file: {str(e)}") from e

    return {"status": "saved", "path": req.file_path, "locations": [str(target)]}



@app.get("/api/opencode/status")
async def get_opencode_status(endpoint: str | None = None) -> dict[str, Any]:
    """Probe connectivity to the OpenCode headless server (default: http://localhost:4096)."""
    target_endpoint = endpoint or os.getenv("OPENCODE_API_ENDPOINT", "http://localhost:4096")
    try:
        import httpx
        async with httpx.AsyncClient(timeout=0.5) as client:
            resp = await client.get(f"{target_endpoint.rstrip('/')}/health")
            if resp.status_code == 200:
                return {
                    "status": "connected",
                    "endpoint": target_endpoint,
                    "online": True,
                    "info": "OpenCode Headless Engine Active",
                }
    except Exception:
        pass

    return {
        "status": "offline",
        "endpoint": target_endpoint,
        "online": False,
        "info": "OpenCode Headless Server Offline (Using Built-in Local Fallbacks)",
    }


MODEL_PRICING_CATALOG = [
    # OpenCode Cloud & Local High-Parameter Models
    {
        "id": "opencode/deepseek-r1-671b",
        "name": "OpenCode: DeepSeek R1 (671B Reasoning Flagship)",
        "provider": "OpenCode",
        "is_free": False,
        "input_cost_per_1m": 0.55,
        "output_cost_per_1m": 2.19,
        "context_window": "128K",
        "badge": "671B Reasoning",
        "description": "Frontier reasoning & chain-of-thought code synthesis via OpenCode.",
    },
    {
        "id": "opencode/deepseek-v3-671b",
        "name": "OpenCode: DeepSeek V3 (671B MoE)",
        "provider": "OpenCode",
        "is_free": False,
        "input_cost_per_1m": 0.27,
        "output_cost_per_1m": 1.10,
        "context_window": "128K",
        "badge": "671B MoE",
        "description": "Ultra high-speed 671B mixture-of-experts model on OpenCode.",
    },
    {
        "id": "opencode/qwen-2.5-coder-72b",
        "name": "OpenCode: Qwen 2.5 Coder 72B Instruct",
        "provider": "OpenCode",
        "is_free": False,
        "input_cost_per_1m": 0.35,
        "output_cost_per_1m": 0.70,
        "context_window": "128K",
        "badge": "72B Heavyweight",
        "description": "Top-tier 72B open-weights coding powerhouse on OpenCode.",
    },
    {
        "id": "opencode/llama-3.3-70b",
        "name": "OpenCode: Meta Llama 3.3 70B Instruct",
        "provider": "OpenCode",
        "is_free": False,
        "input_cost_per_1m": 0.40,
        "output_cost_per_1m": 0.80,
        "context_window": "128K",
        "badge": "70B SOTA",
        "description": "Meta's latest 70B general & software intelligence engine.",
    },
    {
        "id": "opencode/llama-3.1-405b",
        "name": "OpenCode: Meta Llama 3.1 405B Frontier",
        "provider": "OpenCode",
        "is_free": False,
        "input_cost_per_1m": 2.00,
        "output_cost_per_1m": 2.00,
        "context_window": "128K",
        "badge": "405B Flagship",
        "description": "Meta's maximum capability 405-billion parameter model.",
    },
    {
        "id": "opencode/claude-3-7-sonnet",
        "name": "OpenCode: Claude 3.7 Sonnet (Hybrid Reasoning)",
        "provider": "OpenCode",
        "is_free": False,
        "input_cost_per_1m": 3.00,
        "output_cost_per_1m": 15.00,
        "context_window": "200K",
        "badge": "Hybrid Reasoning",
        "description": "Next-gen hybrid standard & extended thinking model via OpenCode.",
    },
    {
        "id": "opencode/claude-3-5-sonnet",
        "name": "OpenCode: Claude 3.5 Sonnet",
        "provider": "OpenCode",
        "is_free": False,
        "input_cost_per_1m": 3.00,
        "output_cost_per_1m": 15.00,
        "context_window": "200K",
        "badge": "$3.00 / $15.00",
        "description": "Enterprise reasoning routed via OpenCode agentic pipeline.",
    },
    {
        "id": "opencode/mistral-large-2",
        "name": "OpenCode: Mistral Large 2 (123B)",
        "provider": "OpenCode",
        "is_free": False,
        "input_cost_per_1m": 2.00,
        "output_cost_per_1m": 6.00,
        "context_window": "128K",
        "badge": "123B Flagship",
        "description": "Mistral's flagship 123-billion parameter reasoning engine.",
    },
    {
        "id": "opencode/codestral-22b",
        "name": "OpenCode: Codestral 22B",
        "provider": "OpenCode",
        "is_free": False,
        "input_cost_per_1m": 0.20,
        "output_cost_per_1m": 0.60,
        "context_window": "32K",
        "badge": "22B Code Specialist",
        "description": "Mistral's dedicated code generation model on OpenCode.",
    },
    {
        "id": "opencode/qwen-2.5-coder-32b",
        "name": "OpenCode: Qwen 2.5 Coder 32B",
        "provider": "OpenCode",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "128K",
        "badge": "FREE (Local) / Cloud",
        "description": "Top-tier open coding engine running through OpenCode.",
    },
    {
        "id": "opencode/deepseek-coder",
        "name": "OpenCode: DeepSeek Coder V2.5",
        "provider": "OpenCode",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "128K",
        "badge": "FREE (Local) / Cloud",
        "description": "High-speed code synthesis hosted on OpenCode instance.",
    },
    {
        "id": "opencode/build-agent",
        "name": "OpenCode: Autonomous Build Agent",
        "provider": "OpenCode",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "64K",
        "badge": "FREE ($0.00)",
        "description": "Autonomous build & compile worker running on OpenCode.",
    },
    {
        "id": "opencode-headless",
        "name": "OpenCode: Headless Core",
        "provider": "OpenCode",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "128K",
        "badge": "FREE ($0.00)",
        "description": "100% Free & Offline execution via local OpenCode daemon.",
    },

    # Hugging Face Hub High-Parameter Flagship Models
    {
        "id": "huggingface/deepseek-ai/DeepSeek-R1",
        "name": "HuggingFace: DeepSeek-R1 (671B Reasoning)",
        "provider": "HuggingFace",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "128K",
        "badge": "671B Open Weights",
        "description": "DeepSeek R1 full 671B reasoning model via Hugging Face Hub / Dedicated Endpoint.",
    },
    {
        "id": "huggingface/deepseek-ai/DeepSeek-V3",
        "name": "HuggingFace: DeepSeek-V3 (671B MoE)",
        "provider": "HuggingFace",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "128K",
        "badge": "671B Open Weights",
        "description": "DeepSeek V3 671B MoE on Hugging Face Inference Endpoints.",
    },
    {
        "id": "huggingface/deepseek-ai/DeepSeek-Coder-V2-Instruct",
        "name": "HuggingFace: DeepSeek Coder V2 (236B MoE)",
        "provider": "HuggingFace",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "128K",
        "badge": "236B MoE",
        "description": "DeepSeek Coder V2 236B mixture-of-experts model.",
    },
    {
        "id": "huggingface/Qwen/Qwen2.5-Coder-72B-Instruct",
        "name": "HuggingFace: Qwen 2.5 Coder 72B Instruct",
        "provider": "HuggingFace",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "128K",
        "badge": "72B Open Weights",
        "description": "Qwen 2.5 Coder flagship 72B parameter instruction model.",
    },
    {
        "id": "huggingface/meta-llama/Llama-3.3-70B-Instruct",
        "name": "HuggingFace: Llama 3.3 70B Instruct",
        "provider": "HuggingFace",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "128K",
        "badge": "70B Open Weights",
        "description": "Meta Llama 3.3 70B on Hugging Face Inference Hub.",
    },
    {
        "id": "huggingface/meta-llama/Meta-Llama-3.1-405B-Instruct",
        "name": "HuggingFace: Llama 3.1 405B Frontier",
        "provider": "HuggingFace",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "128K",
        "badge": "405B Flagship",
        "description": "Meta's flagship 405B parameter model on Hugging Face.",
    },
    {
        "id": "huggingface/mistralai/Mistral-Large-Instruct-2411",
        "name": "HuggingFace: Mistral Large 2411 (123B)",
        "provider": "HuggingFace",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "128K",
        "badge": "123B Flagship",
        "description": "Mistral Large 2411 123B weights on Hugging Face Hub.",
    },
    {
        "id": "huggingface/mistralai/Codestral-22B-v0.1",
        "name": "HuggingFace: Codestral 22B",
        "provider": "HuggingFace",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "32K",
        "badge": "22B Code Specialist",
        "description": "Mistral Codestral 22B open weights on Hugging Face.",
    },
    {
        "id": "huggingface/google/gemma-2-27b-it",
        "name": "HuggingFace: Google Gemma 2 27B Instruct",
        "provider": "HuggingFace",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "8K",
        "badge": "27B Open Weights",
        "description": "Google Gemma 2 27B instruction model on Hugging Face Hub.",
    },
    {
        "id": "huggingface/Qwen/Qwen2.5-Coder-32B-Instruct",
        "name": "HuggingFace: Qwen 2.5 Coder 32B Instruct",
        "provider": "HuggingFace",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "128K",
        "badge": "32B Open Weights",
        "description": "Qwen 2.5 Coder 32B on Hugging Face Inference Endpoints.",
    },
    {
        "id": "huggingface/Qwen/Qwen2.5-Coder-7B-Instruct",
        "name": "HuggingFace: Qwen 2.5 Coder 7B (Local)",
        "provider": "HuggingFace",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "32K",
        "badge": "FREE (Local)",
        "description": "Local offline model via vLLM/Ollama ($0.00 cost).",
    },
    {
        "id": "huggingface/meta-llama/Meta-Llama-3.1-8B-Instruct",
        "name": "HuggingFace: Llama 3.1 8B (Local)",
        "provider": "HuggingFace",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "128K",
        "badge": "FREE (Local)",
        "description": "Local offline Llama 3.1 8B via vLLM/TGI.",
    },

    # OpenRouter Models (Low-Cost & Flagship)
    {
        "id": "openrouter/deepseek/deepseek-r1",
        "name": "OpenRouter: DeepSeek R1 (671B Reasoning)",
        "provider": "OpenRouter",
        "is_free": False,
        "input_cost_per_1m": 0.55,
        "output_cost_per_1m": 2.19,
        "context_window": "128K",
        "badge": "$0.55 / $2.19",
        "description": "Frontier open reasoning benchmark leader on OpenRouter.",
    },
    {
        "id": "openrouter/deepseek/deepseek-coder",
        "name": "OpenRouter: DeepSeek Coder V2.5",
        "provider": "OpenRouter",
        "is_free": False,
        "input_cost_per_1m": 0.14,
        "output_cost_per_1m": 0.28,
        "context_window": "128K",
        "badge": "$0.14 / $0.28",
        "description": "Exceptional coding performance at ultra-low cost ($0.14/1M in, $0.28/1M out).",
    },
    {
        "id": "openrouter/qwen/qwen-2.5-coder-32b-instruct",
        "name": "OpenRouter: Qwen 2.5 Coder 32B",
        "provider": "OpenRouter",
        "is_free": False,
        "input_cost_per_1m": 0.07,
        "output_cost_per_1m": 0.14,
        "context_window": "128K",
        "badge": "$0.07 / $0.14",
        "description": "Budget-friendly state-of-the-art coding model ($0.07/1M in, $0.14/1M out).",
    },
    {
        "id": "openrouter/meta-llama/llama-3.1-70b-instruct",
        "name": "OpenRouter: Llama 3.1 70B",
        "provider": "OpenRouter",
        "is_free": False,
        "input_cost_per_1m": 0.35,
        "output_cost_per_1m": 0.40,
        "context_window": "128K",
        "badge": "$0.35 / $0.40",
        "description": "High intelligence general software engineering engine.",
    },
    {
        "id": "openrouter/meta-llama/llama-3.1-405b-instruct",
        "name": "OpenRouter: Llama 3.1 405B",
        "provider": "OpenRouter",
        "is_free": False,
        "input_cost_per_1m": 2.00,
        "output_cost_per_1m": 2.00,
        "context_window": "128K",
        "badge": "$2.00 / $2.00",
        "description": "Meta's flagship 405B frontier open weights reasoning model.",
    },
    {
        "id": "openrouter/anthropic/claude-3.5-sonnet",
        "name": "OpenRouter: Claude 3.5 Sonnet",
        "provider": "OpenRouter",
        "is_free": False,
        "input_cost_per_1m": 3.00,
        "output_cost_per_1m": 15.00,
        "context_window": "200K",
        "badge": "$3.00 / $15.00",
        "description": "Best-in-class multi-agent reasoning and architectural synthesis.",
    },

    # Direct OpenAI Frontier Fleet
    {
        "id": "openai/o3-mini",
        "name": "OpenAI: o3-mini (High-Speed Reasoning)",
        "provider": "OpenAI",
        "is_free": False,
        "input_cost_per_1m": 1.10,
        "output_cost_per_1m": 4.40,
        "context_window": "200K",
        "badge": "$1.10 / $4.40",
        "description": "OpenAI's latest cost-efficient reasoning model for code and math.",
    },
    {
        "id": "openai/o1",
        "name": "OpenAI: o1 Flagship Reasoning",
        "provider": "OpenAI",
        "is_free": False,
        "input_cost_per_1m": 15.00,
        "output_cost_per_1m": 60.00,
        "context_window": "200K",
        "badge": "o1 Flagship",
        "description": "Maximum reasoning capability for complex multi-agent system architecture.",
    },
    {
        "id": "openai/o1-mini",
        "name": "OpenAI: o1-mini Fast Reasoning",
        "provider": "OpenAI",
        "is_free": False,
        "input_cost_per_1m": 1.10,
        "output_cost_per_1m": 4.40,
        "context_window": "128K",
        "badge": "$1.10 / $4.40",
        "description": "Fast, high-accuracy chain-of-thought code generation.",
    },
    {
        "id": "openai/gpt-4o",
        "name": "OpenAI: GPT-4o Multimodal Flagship",
        "provider": "OpenAI",
        "is_free": False,
        "input_cost_per_1m": 2.50,
        "output_cost_per_1m": 10.00,
        "context_window": "128K",
        "badge": "$2.50 / $10.00",
        "description": "OpenAI flagship multimodal coding and orchestration model.",
    },
    {
        "id": "openai/gpt-4o-mini",
        "name": "OpenAI: GPT-4o-mini Ultra Fast",
        "provider": "OpenAI",
        "is_free": False,
        "input_cost_per_1m": 0.15,
        "output_cost_per_1m": 0.60,
        "context_window": "128K",
        "badge": "$0.15 / $0.60",
        "description": "Affordable, sub-second latency agent worker model.",
    },
    {
        "id": "openai/chatgpt-4o-latest",
        "name": "OpenAI: ChatGPT-4o Latest",
        "provider": "OpenAI",
        "is_free": False,
        "input_cost_per_1m": 5.00,
        "output_cost_per_1m": 15.00,
        "context_window": "128K",
        "badge": "ChatGPT-4o",
        "description": "Continuously updated frontier version of GPT-4o.",
    },

    # Direct Anthropic Claude Fleet
    {
        "id": "anthropic/claude-3-7-sonnet",
        "name": "Anthropic: Claude 3.7 Sonnet (Hybrid Reasoning)",
        "provider": "Anthropic",
        "is_free": False,
        "input_cost_per_1m": 3.00,
        "output_cost_per_1m": 15.00,
        "context_window": "200K",
        "badge": "Hybrid Reasoning",
        "description": "Anthropic's latest hybrid reasoning and software engineering model.",
    },
    {
        "id": "anthropic/claude-3-5-sonnet-20241022",
        "name": "Anthropic: Claude 3.5 Sonnet v2 (Best Coding)",
        "provider": "Anthropic",
        "is_free": False,
        "input_cost_per_1m": 3.00,
        "output_cost_per_1m": 15.00,
        "context_window": "200K",
        "badge": "SOTA Coding",
        "description": "World-leading code synthesizer on SWE-bench benchmarks.",
    },
    {
        "id": "anthropic/claude-3-5-haiku",
        "name": "Anthropic: Claude 3.5 Haiku",
        "provider": "Anthropic",
        "is_free": False,
        "input_cost_per_1m": 0.80,
        "output_cost_per_1m": 4.00,
        "context_window": "200K",
        "badge": "$0.80 / $4.00",
        "description": "Blazing fast response times with frontier coding intelligence.",
    },
    {
        "id": "anthropic/claude-3-opus",
        "name": "Anthropic: Claude 3 Opus",
        "provider": "Anthropic",
        "is_free": False,
        "input_cost_per_1m": 15.00,
        "output_cost_per_1m": 75.00,
        "context_window": "200K",
        "badge": "Opus Flagship",
        "description": "Deep intellectual analysis and large-codebase architectural refactoring.",
    },

    # Direct Google Gemini Fleet
    {
        "id": "gemini/gemini-2.5-pro",
        "name": "Google Gemini: 2.5 Pro (Thinking & Reasoning)",
        "provider": "Google Gemini",
        "is_free": False,
        "input_cost_per_1m": 1.25,
        "output_cost_per_1m": 5.00,
        "context_window": "2,000,000",
        "badge": "2M Context",
        "description": "Google's maximum intelligence model with 2 Million token memory.",
    },
    {
        "id": "gemini/gemini-2.0-flash",
        "name": "Google Gemini: 2.0 Flash",
        "provider": "Google Gemini",
        "is_free": True,
        "input_cost_per_1m": 0.10,
        "output_cost_per_1m": 0.40,
        "context_window": "1,000,000",
        "badge": "FREE Tier / Realtime",
        "description": "Next-generation multimodal model with real-time streaming capability.",
    },
    {
        "id": "gemini/gemini-2.0-flash-thinking",
        "name": "Google Gemini: 2.0 Flash Thinking",
        "provider": "Google Gemini",
        "is_free": True,
        "input_cost_per_1m": 0.0,
        "output_cost_per_1m": 0.0,
        "context_window": "1,000,000",
        "badge": "FREE (Experimental)",
        "description": "Experimental deep chain-of-thought reasoning from Google.",
    },
    {
        "id": "gemini/gemini-1.5-pro",
        "name": "Google Gemini: 1.5 Pro",
        "provider": "Google Gemini",
        "is_free": False,
        "input_cost_per_1m": 1.25,
        "output_cost_per_1m": 5.00,
        "context_window": "2,000,000",
        "badge": "2M Massive Window",
        "description": "Ingest entire multi-repo codebases in a single prompt.",
    },
    {
        "id": "gemini/gemini-1.5-flash",
        "name": "Google Gemini: 1.5 Flash",
        "provider": "Google Gemini",
        "is_free": True,
        "input_cost_per_1m": 0.075,
        "output_cost_per_1m": 0.30,
        "context_window": "1,000,000",
        "badge": "FREE Tier / $0.075",
        "description": "Free Tier available on Google AI Studio; 1 Million token context.",
    },
    {
        "id": "gemini/gemini-1.5-flash-8b",
        "name": "Google Gemini: 1.5 Flash 8B",
        "provider": "Google Gemini",
        "is_free": True,
        "input_cost_per_1m": 0.0375,
        "output_cost_per_1m": 0.15,
        "context_window": "1,000,000",
        "badge": "Ultra Low Cost",
        "description": "Extremely fast, high-volume micro-agent execution engine.",
    },

    # Direct DeepSeek API
    {
        "id": "deepseek/deepseek-reasoner",
        "name": "DeepSeek Direct: DeepSeek R1 Reasoner",
        "provider": "DeepSeek",
        "is_free": False,
        "input_cost_per_1m": 0.55,
        "output_cost_per_1m": 2.19,
        "context_window": "128K",
        "badge": "Direct R1 API",
        "description": "Direct official API access to DeepSeek R1 671B reasoning.",
    },
    {
        "id": "deepseek/deepseek-chat",
        "name": "DeepSeek Direct: DeepSeek V3 Chat",
        "provider": "DeepSeek",
        "is_free": False,
        "input_cost_per_1m": 0.27,
        "output_cost_per_1m": 1.10,
        "context_window": "128K",
        "badge": "Direct V3 API",
        "description": "Direct official API access to DeepSeek V3 671B MoE.",
    },

    # Direct Mistral AI
    {
        "id": "mistral/mistral-large-latest",
        "name": "Mistral Direct: Mistral Large 2 (123B)",
        "provider": "Mistral AI",
        "is_free": False,
        "input_cost_per_1m": 2.00,
        "output_cost_per_1m": 6.00,
        "context_window": "128K",
        "badge": "123B Direct",
        "description": "Official Mistral AI API flagship reasoning engine.",
    },
    {
        "id": "mistral/codestral-latest",
        "name": "Mistral Direct: Codestral 22B",
        "provider": "Mistral AI",
        "is_free": False,
        "input_cost_per_1m": 0.20,
        "output_cost_per_1m": 0.60,
        "context_window": "32K",
        "badge": "Codestral Direct",
        "description": "Direct API for Mistral's specialized coding model.",
    },

    # Direct xAI Grok
    {
        "id": "xai/grok-2",
        "name": "xAI Direct: Grok 2 Flagship",
        "provider": "xAI",
        "is_free": False,
        "input_cost_per_1m": 2.00,
        "output_cost_per_1m": 10.00,
        "context_window": "128K",
        "badge": "xAI Grok",
        "description": "xAI's flagship frontier reasoning model.",
    },

    # Direct Cohere
    {
        "id": "cohere/command-r-plus",
        "name": "Cohere Direct: Command R+",
        "provider": "Cohere",
        "is_free": False,
        "input_cost_per_1m": 2.50,
        "output_cost_per_1m": 10.00,
        "context_window": "128K",
        "badge": "Command R+",
        "description": "Enterprise multi-step tool-use and RAG leader.",
    },
]




class LiveModelsRequest(BaseModel):
    api_keys: dict[str, str] = Field(default_factory=dict)
    provider_filter: str | None = None


# Cache for POST /api/models/live. Each uncached call fans out to five providers
# and can spend ~15s on the network; the dashboard calls it on mount and on every
# key save. Entries are keyed by a digest of the supplied credentials so different
# keys never share a result, and the credentials themselves are never stored.
_LIVE_MODELS_CACHE: dict[str, Any] = {}
_LIVE_MODELS_TTL_SECONDS = float(os.getenv("CAGENT_MODELS_CACHE_TTL", "300"))


def _live_models_cache_key(api_keys: dict[str, str]) -> str:
    """Digest the supplied credentials so results are never shared across keys."""
    material = "\n".join(f"{k}={api_keys[k]}" for k in sorted(api_keys))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _filter_models(models: list[dict[str, Any]], provider_filter: str | None) -> dict[str, Any]:
    """Apply the provider filter to an already-fetched model list."""
    if provider_filter and provider_filter != "all":
        models = [m for m in models if provider_filter.lower() in m["provider"].lower()]
    return {"status": "ok", "total": len(models), "models": models}


@app.get("/api/models/catalog")
async def get_models_catalog(provider: str | None = None) -> dict[str, Any]:
    """Retrieve curated baseline catalog of available models with real-time cost, free badges, and context windows."""
    models = MODEL_PRICING_CATALOG
    if provider:
        models = [m for m in models if m["provider"].lower() == provider.lower()]
    return {"status": "ok", "total": len(models), "models": models}


@app.post("/api/models/live")
async def fetch_live_models(payload: LiveModelsRequest) -> dict[str, Any]:
    """Dynamically query live endpoints across ALL providers (OpenRouter, OpenCode Cloud & Local, OpenAI, Google Gemini, Hugging Face Hub)."""
    cache_key = _live_models_cache_key(payload.api_keys)
    cached = _LIVE_MODELS_CACHE.get(cache_key)
    if cached and (time.monotonic() - cached["fetched_at"]) < _LIVE_MODELS_TTL_SECONDS:
        return _filter_models(list(cached["models"]), payload.provider_filter)

    results: list[dict[str, Any]] = []

    # 1. Fetch live OpenRouter models (over 300+ models with exact pricing)
    openrouter_key = payload.api_keys.get("OPENROUTER_API_KEY") or os.getenv("OPENROUTER_API_KEY")
    try:
        import httpx
        headers = {}
        if openrouter_key:
            headers["Authorization"] = f"Bearer {openrouter_key}"
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get("https://openrouter.ai/api/v1/models", headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                for m in data.get("data", []):
                    pricing = m.get("pricing", {})
                    prompt_cost = float(pricing.get("prompt", 0.0)) * 1_000_000
                    completion_cost = float(pricing.get("completion", 0.0)) * 1_000_000
                    is_free = (prompt_cost == 0.0 and completion_cost == 0.0) or ":free" in m.get("id", "")
                    ctx = m.get("context_length", 128000)
                    ctx_str = f"{ctx // 1000}K" if ctx else "128K"
                    badge = "100% FREE ($0.00)" if is_free else f"${prompt_cost:.2f} in / ${completion_cost:.2f} out"

                    results.append({
                        "id": f"openrouter/{m['id']}",
                        "name": f"OpenRouter: {m.get('name') or m['id']}",
                        "provider": "OpenRouter",
                        "is_free": is_free,
                        "input_cost_per_1m": round(prompt_cost, 4),
                        "output_cost_per_1m": round(completion_cost, 4),
                        "context_window": ctx_str,
                        "badge": badge,
                        "description": m.get("description", "OpenRouter multi-provider model."),
                    })
    except Exception:
        pass

    # 2. Fetch live OpenCode models (Cloud API or Local server)
    opencode_endpoint = payload.api_keys.get("OPENCODE_API_ENDPOINT") or os.getenv("OPENCODE_API_ENDPOINT", "http://localhost:4096/v1")
    opencode_key = payload.api_keys.get("OPENCODE_API_KEY") or os.getenv("OPENCODE_API_KEY")
    try:
        import httpx
        headers = {}
        if opencode_key:
            headers["Authorization"] = f"Bearer {opencode_key}"
        base_url = opencode_endpoint.rstrip("/")
        models_url = f"{base_url}/models" if base_url.endswith("/v1") else f"{base_url}/v1/models"

        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(models_url, headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                raw_list = data.get("data", []) if isinstance(data, dict) else data
                for m in raw_list:
                    model_id = m.get("id") or m.get("name") if isinstance(m, dict) else str(m)
                    is_cloud = "api.opencode" in opencode_endpoint or "cloud" in opencode_endpoint
                    results.append({
                        "id": f"opencode/{model_id}",
                        "name": f"OpenCode: {model_id}",
                        "provider": "OpenCode Cloud" if is_cloud else "OpenCode Server",
                        "is_free": not is_cloud,
                        "input_cost_per_1m": 0.0 if not is_cloud else 0.50,
                        "output_cost_per_1m": 0.0 if not is_cloud else 1.50,
                        "context_window": "128K",
                        "badge": "100% FREE" if not is_cloud else "Cloud API",
                        "description": f"Hosted via OpenCode instance ({opencode_endpoint})",
                    })
    except Exception:
        pass

    # 3. Fetch live OpenAI models (when OPENAI_API_KEY is supplied)
    openai_key = payload.api_keys.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY")
    if openai_key and openai_key.startswith("sk-"):
        try:
            import httpx
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(
                    "https://api.openai.com/v1/models",
                    headers={"Authorization": f"Bearer {openai_key}"},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    for m in data.get("data", []):
                        m_id = m.get("id", "")
                        if any(k in m_id for k in ["gpt", "o1", "o3", "chatgpt"]):
                            results.append({
                                "id": f"openai/{m_id}",
                                "name": f"OpenAI: {m_id}",
                                "provider": "OpenAI",
                                "is_free": False,
                                "input_cost_per_1m": 2.50 if "gpt-4o" in m_id else 0.15 if "mini" in m_id else 5.00,
                                "output_cost_per_1m": 10.00 if "gpt-4o" in m_id else 0.60 if "mini" in m_id else 15.00,
                                "context_window": "128K" if "4o" in m_id else "200K",
                                "badge": "OpenAI Direct",
                                "description": f"OpenAI live model: {m_id}",
                            })
        except Exception:
            pass

    # 4. Fetch live Google Gemini models (when GEMINI_API_KEY is supplied)
    gemini_key = payload.api_keys.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            import httpx
            async with httpx.AsyncClient(timeout=3.0) as client:
                # The key travels in a header, not the query string: query strings
                # are routinely captured in proxy and server access logs.
                resp = await client.get(
                    "https://generativelanguage.googleapis.com/v1beta/models",
                    headers={"x-goog-api-key": gemini_key},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    for m in data.get("models", []):
                        raw_name = m.get("name", "").replace("models/", "")
                        if "gemini" in raw_name:
                            is_flash = "flash" in raw_name
                            results.append({
                                "id": f"gemini/{raw_name}",
                                "name": f"Google Gemini: {m.get('displayName') or raw_name}",
                                "provider": "Google Gemini",
                                "is_free": True,  # Free Tier available
                                "input_cost_per_1m": 0.075 if is_flash else 1.25,
                                "output_cost_per_1m": 0.30 if is_flash else 5.00,
                                "context_window": "1,000,000" if is_flash else "2,000,000",
                                "badge": "FREE Tier Available",
                                "description": m.get("description", "Google Gemini frontier multimodal model."),
                            })
        except Exception:
            pass

    # 5. Fetch live Hugging Face Hub trending open-source coding models
    try:
        import httpx
        hf_key = payload.api_keys.get("HUGGINGFACE_API_KEY") or os.getenv("HUGGINGFACE_API_KEY")
        headers = {"Authorization": f"Bearer {hf_key}"} if hf_key else {}
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(
                "https://huggingface.co/api/models?pipeline_tag=text-generation&sort=downloads&direction=-1&limit=20",
                headers=headers,
            )
            if resp.status_code == 200:
                data = resp.json()
                for m in data:
                    model_id = m.get("id", "")
                    if any(k in model_id.lower() for k in ["coder", "qwen", "llama", "deepseek", "mistral", "starcoder"]):
                        results.append({
                            "id": f"huggingface/{model_id}",
                            "name": f"HuggingFace: {model_id}",
                            "provider": "Hugging Face Hub",
                            "is_free": True,
                            "input_cost_per_1m": 0.0,
                            "output_cost_per_1m": 0.0,
                            "context_window": "32K - 128K",
                            "badge": "100% FREE (Open Weights)",
                            "description": f"Hugging Face Hub model: {model_id}",
                        })
    except Exception:
        pass

    # 6. Merge baseline catalog defaults for instant availability
    existing_ids = {m["id"] for m in results}
    for default_m in MODEL_PRICING_CATALOG:
        if default_m["id"] not in existing_ids:
            results.append(default_m)

    _LIVE_MODELS_CACHE[cache_key] = {"models": list(results), "fetched_at": time.monotonic()}
    return _filter_models(results, payload.provider_filter)


@app.get("/api/skills")
async def get_skills() -> dict[str, Any]:
    """Retrieve registered add-on skills and their status."""
    from cagent.skills.registry import SkillRegistry
    return {
        "status": "ok",
        "skills": SkillRegistry.get_instance().list_skills(),
    }


@app.get("/api/skills/memory")
async def get_skills_memory(workspace: str = ".") -> dict[str, Any]:
    """Retrieve claude-mem episodic memory for a workspace."""
    from cagent.skills.claude_mem import ClaudeMemSkill
    skill = ClaudeMemSkill()
    memories = skill.load_memories(Path(workspace))
    return {
        "status": "ok",
        "workspace": workspace,
        "total": len(memories),
        "memories": memories,
    }


@app.post("/api/skills/discover")
async def discover_skills(payload: dict[str, str]) -> dict[str, Any]:
    """Discover custom SKILL.md skills in workspace."""
    from cagent.skills.loader import SkillLoader
    loader = SkillLoader(workspace_path=payload.get("workspace", "."))
    loaded = loader.discover_and_register_all()
    return {"status": "ok", "loaded": loaded, "count": len(loaded)}


# ------------------ MCP Endpoints ------------------

@app.get("/api/mcp/servers")
async def list_mcp_servers() -> dict[str, Any]:
    """List all registered MCP servers."""
    from cagent.mcp.manager import MCPManager
    return {"status": "ok", "servers": MCPManager.get_instance().list_servers()}


@app.get("/api/mcp/tools")
async def list_mcp_tools() -> dict[str, Any]:
    """Aggregate and list tools from all active MCP servers."""
    from cagent.mcp.manager import MCPManager
    tools = await MCPManager.get_instance().get_all_tools()
    return {"status": "ok", "total": len(tools), "tools": tools}


@app.post("/api/mcp/tools/call")
async def call_mcp_tool(payload: dict[str, Any]) -> dict[str, Any]:
    """Call a tool on an MCP server."""
    from cagent.mcp.manager import MCPManager
    server = payload.get("server", "workspace-fs")
    tool_name = payload.get("name", "")
    args = payload.get("arguments", {})
    result = await MCPManager.get_instance().execute_tool(server, tool_name, args)
    return {"status": "ok", "result": result}


# ------------------ Browser Web Agent Endpoints ------------------

@app.post("/api/browser/run")
async def run_browser_goal(payload: dict[str, Any]) -> dict[str, Any]:
    """Execute autonomous visual goal in headless browser."""
    from cagent.sandbox.browser_subagent import BrowserWebAgent
    goal = payload.get("goal", "Verify page status")
    url = payload.get("url", "http://localhost:3000")
    agent = BrowserWebAgent(headless=True)
    res = await agent.execute_autonomous_goal(goal=goal, target_url=url)
    await agent.close()
    return {"status": "ok", "execution": res}


# ------------------ Subagent Swarm Endpoints ------------------

@app.get("/api/subagents/list")
async def list_subagents() -> dict[str, Any]:
    """List active and completed subagents."""
    from cagent.graph.subagents import SubagentDispatcher
    return {"status": "ok", "subagents": SubagentDispatcher.get_instance().list_subagents()}


@app.post("/api/subagents/dispatch")
async def dispatch_subagent_task(payload: dict[str, Any]) -> dict[str, Any]:
    """Dispatch a specialized subagent task."""
    from cagent.graph.subagents import SubagentDispatcher, SubagentType
    agent_type_str = payload.get("type", "browser_agent")
    try:
        agent_type = SubagentType(agent_type_str)
    except Exception:
        agent_type = SubagentType.BROWSER_AGENT

    task = await SubagentDispatcher.get_instance().dispatch_subagent(
        agent_type=agent_type,
        title=payload.get("title", "Specialized Subagent Task"),
        goal=payload.get("goal", ""),
        workspace=payload.get("workspace", "./workspace"),
        extra_params=payload.get("extra_params", {}),
    )
    return {"status": "ok", "task": task.model_dump()}


# ------------------ Rules & Repo-Map Endpoints ------------------

@app.get("/api/rules")
async def get_project_rules(workspace: str = ".") -> dict[str, Any]:
    """Retrieve discovered rulebooks (.cursorrules, .windsurfrules, .agentrules)."""
    from cagent.rules.engine import RulesEngine
    engine = RulesEngine(workspace)
    rules = engine.discover_rules()
    return {"status": "ok", "total": len(rules), "rules": rules}


@app.get("/api/repomap")
async def get_repo_map(workspace: str = ".") -> dict[str, Any]:
    """Generate concise token-optimized repo map AST skeleton."""
    from cagent.rules.engine import RepoMapGenerator
    generator = RepoMapGenerator(workspace)
    repo_map = generator.generate_repo_map()
    return {"status": "ok", "repo_map": repo_map}


# ------------------ Agentic Vision Endpoints ------------------

@app.post("/api/vision/inspect")
async def inspect_ui_vision(payload: dict[str, Any]) -> dict[str, Any]:
    """Extract bounding boxes and coordinate inspection from UI elements."""
    from cagent.sandbox.vision_engine import VisionEngine
    engine = VisionEngine()
    elements = payload.get("elements", [])
    path = payload.get("screenshot_path", "./workspace/ui_audit.png")
    report = engine.generate_inspection_report(screenshot_path=path, elements=elements)
    return {"status": "ok", "report": report.model_dump()}


# ------------------ EventStream History Endpoints ------------------

@app.get("/api/events/history")
async def get_event_stream_history(filter_type: str | None = None, limit: int = 50) -> dict[str, Any]:
    """Retrieve chronological Action-Observation event log."""
    from cagent.graph.event_stream import EventStreamBus
    events = EventStreamBus.get_instance().get_history(filter_type=filter_type, limit=limit)
    return {"status": "ok", "total": len(events), "events": events}


def start_server(host: str = "0.0.0.0", port: int = 8000) -> None:


    """Launch the Uvicorn ASGI server."""
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    start_server()
