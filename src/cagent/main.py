"""FastAPI Telemetry Server with Server-Sent Events (SSE) streaming."""

import asyncio
import json
import os
import uuid
from typing import Any, AsyncGenerator, Dict, Optional

import uvicorn
from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
try:
    from sse_starlette.sse import EventSourceResponse
    HAS_SSE_STARLETTE = True
except ImportError:
    HAS_SSE_STARLETTE = False
    from fastapi.responses import StreamingResponse

from cagent.graph.pipeline import create_contract_pipeline
from cagent.graph.state import ComplexityTier, ProjectState
from cagent.sandbox.docker_runner import DockerSandboxManager

app = FastAPI(
    title="MultiAgents Telemetry & Chat API",
    version="2.0.0",
    description="Server-Sent Events streaming telemetry and conversational chatbot API for contract-driven multi-agent pipelines.",
)

# CORS Configuration
origins = os.getenv("CAGENT_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory session registry for telemetry streams & chat threads
PROJECT_SESSIONS: Dict[str, Dict[str, Any]] = {}
EVENT_QUEUES: Dict[str, asyncio.Queue] = {}
CHAT_SESSIONS: Dict[str, Dict[str, Any]] = {}


class RunProjectRequest(BaseModel):
    """Payload to trigger an asynchronous contract-agent execution."""

    prompt: str = Field(description="Task description / issue statement")
    workspace_path: str = Field(default="./workspace", description="Target workspace directory")
    max_retries: int = Field(default=2, description="Circuit-breaker retry bound K")
    thread_id: Optional[str] = Field(default=None, description="Optional custom session identifier")


class RunProjectResponse(BaseModel):
    """Response containing thread ID for SSE event subscription."""

    thread_id: str
    status: str
    stream_url: str


class ChatMessageRequest(BaseModel):
    """Payload for conversational multi-agent chat."""

    thread_id: str = Field(default="chat_session_default", description="Conversation session identifier")
    message: str = Field(description="User prompt or instruction")
    workspace_path: str = Field(default="./workspace", description="Target workspace path")


@app.get("/health")
async def health_check() -> Dict[str, str]:
    """Service health verification endpoint."""
    return {"status": "healthy", "service": "contract-agent", "version": "2.0.0"}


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
                    event_data = {
                        "thread_id": thread_id,
                        "node": node_name,
                        "state": _serialize_state_element(node_state),
                    }
                    if queue:
                        await queue.put({"event": "node_update", "data": json.dumps(event_data)})
                    PROJECT_SESSIONS[thread_id]["latest_node"] = node_name
                    PROJECT_SESSIONS[thread_id]["state"] = _serialize_state_element(node_state)
        else:
            for chunk in pipeline.stream(initial_state, config=config):
                for node_name, node_state in chunk.items():
                    event_data = {
                        "thread_id": thread_id,
                        "node": node_name,
                        "state": _serialize_state_element(node_state),
                    }
                    if queue:
                        await queue.put({"event": "node_update", "data": json.dumps(event_data)})
                    PROJECT_SESSIONS[thread_id]["latest_node"] = node_name
                    PROJECT_SESSIONS[thread_id]["state"] = _serialize_state_element(node_state)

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
        return obj.model_dump()
    if isinstance(obj, dict):
        return {k: _serialize_state_element(v) for k, v in obj.items()}
    if isinstance(obj, list):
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
async def get_project_status(thread_id: str) -> Dict[str, Any]:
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
        async def event_generator() -> AsyncGenerator[Dict[str, str], None]:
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
async def handle_chat(req: ChatMessageRequest) -> Any:
    """Initializes or continues an agentic conversation thread streaming step events in real time."""
    thread_id = req.thread_id or f"chat_{uuid.uuid4().hex[:8]}"

    if thread_id not in CHAT_SESSIONS:
        sandbox = DockerSandboxManager(workspace_path=req.workspace_path)
        try:
            await sandbox.initialize()
        except Exception:
            pass  # Fall back to local execution gracefully if Docker daemon is not active

        CHAT_SESSIONS[thread_id] = {
            "sandbox": sandbox,
            "history": [],
            "state": {
                "prompt": req.message,
                "workspace_path": req.workspace_path,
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
            },
        }
    else:
        # Preserve session contracts and update user instruction
        session_state = CHAT_SESSIONS[thread_id]["state"]
        session_state["prompt"] = req.message
        session_state["status"] = "in_progress"
        session_state["iteration_count"] = 0

    session_data = CHAT_SESSIONS[thread_id]
    current_state = session_data["state"]
    current_state["prompt"] = req.message
    pipeline = create_contract_pipeline()
    config = {"configurable": {"thread_id": thread_id, "sandbox": session_data.get("sandbox")}}

    NODE_NAME_MAP = {
        "task_decomposer_node": "complexity_scoring",
        "contract_synthesizer_node": "contract_generation",
        "worker_node": "worker_execution",
        "verifier_node": "sandbox_deterministic_verification",
        "refactor_node": "refactor_loop",
        "finalize_node": "pipeline_completion",
    }

    async def stream_agent_events() -> AsyncGenerator[str, None]:
        try:
            # Yield initial acknowledgment
            init_payload = {
                "agent": "complexity_scoring",
                "data": {"status": "analyzing", "prompt": req.message, "thread_id": thread_id},
            }
            yield f"event: agent_event\ndata: {json.dumps(init_payload)}\n\n"
            yield f"data: {json.dumps(init_payload)}\n\n"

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
                        # Save state back into session memory
                        if isinstance(node_output, dict):
                            current_state.update(clean_data)
                        event_payload = {"agent": mapped_agent, "data": clean_data}
                        yield f"event: agent_event\ndata: {json.dumps(event_payload)}\n\n"
                        yield f"data: {json.dumps(event_payload)}\n\n"
            else:
                for chunk in pipeline.stream(current_state, config=config):
                    for node_name, node_output in chunk.items():
                        mapped_agent = NODE_NAME_MAP.get(node_name, node_name)
                        clean_data = _serialize_state_element(node_output)
                        if isinstance(node_output, dict):
                            current_state.update(clean_data)
                        event_payload = {"agent": mapped_agent, "data": clean_data}
                        yield f"event: agent_event\ndata: {json.dumps(event_payload)}\n\n"
                        yield f"data: {json.dumps(event_payload)}\n\n"

            done_payload = {"status": "done", "thread_id": thread_id}
            yield f"event: done\ndata: {json.dumps(done_payload)}\n\n"
            yield f"data: {json.dumps({'agent': 'done', 'data': done_payload})}\n\n"
        except Exception as e:
            error_payload = {"agent": "error", "data": {"error": str(e)}}
            yield f"event: error\ndata: {json.dumps(error_payload)}\n\n"
            yield f"data: {json.dumps(error_payload)}\n\n"

    return StreamingResponse(stream_agent_events(), media_type="text/event-stream")


def start_server(host: str = "0.0.0.0", port: int = 8000) -> None:
    """Launch the Uvicorn ASGI server."""
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    start_server()
