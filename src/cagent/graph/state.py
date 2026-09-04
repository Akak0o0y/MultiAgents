"""State representations and Pydantic models for contract-agent."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field
from typing_extensions import TypedDict


class ComplexityTier(str, Enum):
    """Model tier classification based on task complexity score."""

    TIER_1_FLASH = "Tier 1 (Flash / Low Latency)"
    TIER_2_SONNET = "Tier 2 (Sonnet / General Engineering)"
    TIER_3_REASONING = "Tier 3 (Reasoning / High Complexity)"


class ContractType(str, Enum):
    """Supported contract definition standards."""

    TYPESCRIPT_DTS = "typescript_dts"
    OPENAPI_JSON = "openapi_json"
    OPENAPI_YAML = "openapi_yaml"
    PYTHON_STUB = "python_stub"


class ContractData(BaseModel):
    """Immutable contract specification signed with a cryptographic SHA-256 digest."""

    contract_path: str = Field(description="Relative path of the contract file, e.g. contracts/api.d.ts")
    content: str = Field(description="Contract definitions (TypeScript interface or OpenAPI schema)")
    sha256_hash: str = Field(description="Cryptographic SHA-256 digest of the contract content")
    version: str = Field(default="1.0.0", description="Semantic version of the contract")
    contract_type: ContractType = Field(default=ContractType.TYPESCRIPT_DTS, description="Contract dialect")
    endpoints: list[str] = Field(default_factory=list, description="List of exposed endpoints or interfaces")
    type_definitions: list[str] = Field(default_factory=list, description="List of exported types/structs")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Arbitrary contract metadata")


class TaskDefinition(BaseModel):
    """Isolated task slice assigned to an individual worker agent."""

    task_id: str = Field(description="Unique identifier for the subtask")
    title: str = Field(description="Short title of the task")
    description: str = Field(description="Detailed technical requirements")
    assigned_contract_path: str = Field(description="Path to the contract governing this task")
    target_files: list[str] = Field(default_factory=list, description="Target files the worker is permitted to edit")
    complexity_score: float = Field(default=0.5, description="Heuristic score for this task")
    model_tier: ComplexityTier = Field(default=ComplexityTier.TIER_2_SONNET, description="Selected LLM tier")
    status: str = Field(default="pending", description="pending | in_progress | completed | failed")


class WorkerManifest(BaseModel):
    """Minimal JSON manifest emitted by a worker agent upon completion."""

    agent_id: str = Field(description="Worker agent identifier")
    task_id: str = Field(description="Associated task identifier")
    active_contract_hash: str = Field(description="SHA-256 hash of the contract used during generation")
    files_written: list[str] = Field(default_factory=list, description="List of files written to disk")
    ast_exports: list[str] = Field(default_factory=list, description="Exported symbols/functions parsed from code")
    dependencies_installed: list[str] = Field(default_factory=list, description="Third-party dependencies added")
    deterministic_check_passed: bool = Field(default=False, description="Whether local pre-check succeeded")
    execution_time_ms: float = Field(default=0.0, description="Worker runtime in milliseconds")
    error_summary: str | None = Field(default=None, description="Optional error summary if pre-check failed")


class VerificationResult(BaseModel):
    """Zero-token deterministic sandbox verification result."""

    passed: bool = Field(description="Whether compiler/test suite passed with exit code 0")
    exit_code: int = Field(default=0, description="Process exit code")
    stdout: str = Field(default="", description="Captured standard output")
    stderr: str = Field(default="", description="Captured standard error")
    target_file: str | None = Field(default=None, description="Culprit file for compiler failure")
    error_line_number: int | None = Field(default=None, description="Culprit line number")
    ast_error_slice: str | None = Field(
        default=None, description="Localized +-5 AST lines surrounding the error"
    )
    compiler_used: str = Field(default="tsc", description="Compiler or test harness used (tsc, pytest, cargo)")
    duration_ms: float = Field(default=0.0, description="Sandbox verification duration in milliseconds")


class ProjectState(TypedDict):
    """Complete LangGraph state dictionary for contract-agent execution."""

    # Input specifications
    prompt: str
    workspace_path: str
    max_retries: int
    thread_id: str

    # Heuristic scoring & Routing
    complexity_score: float
    model_tier: ComplexityTier
    weights: dict[str, float]

    # Contract specifications
    contracts: dict[str, ContractData]
    active_contract_hash: str

    # Task allocation
    tasks: list[TaskDefinition]
    current_task_index: int

    # Worker output manifests
    manifests: list[WorkerManifest]

    # Deterministic verification & RFC loop
    verification_results: list[VerificationResult]
    iteration_count: int
    circuit_breaker_triggered: bool

    # Latest worker output, surfaced to the telemetry stream and dashboard.
    # These were returned by worker_node and consumed by the frontend long before
    # they were declared here.
    code_content: str
    file_path: str

    # Human-In-The-Loop & Final Artifacts
    hitl_required: bool
    hitl_reason: str | None
    git_patch: str | None
    status: str
    error: str | None
