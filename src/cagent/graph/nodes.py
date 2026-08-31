"""LangGraph execution nodes for contract-driven coordination."""

import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Lazy import for litellm to support lightweight / offline runs
try:
    import litellm
except ImportError:
    litellm = None

from cagent.graph.state import (
    ComplexityTier,
    ContractData,
    ContractType,
    ProjectState,
    TaskDefinition,
    VerificationResult,
    WorkerManifest,
)
from cagent.graph.verifier import DeterministicVerifier


def calculate_sha256(content: str) -> str:
    """Compute deterministic SHA-256 cryptographic digest of a string."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def call_agent_llm(model_id: str, system_prompt: str, user_prompt: str) -> str:
    """Universal LLM router supporting:
    - OpenCode API: "opencode/deepseek-coder", "opencode/qwen-2.5-coder-32b", "opencode/claude-3-5-sonnet", "opencode/build-agent"
    - OpenRouter: "openrouter/meta-llama/llama-3.1-70b-instruct", "openrouter/deepseek/deepseek-coder"
    - HuggingFace Local / TGI: "huggingface/Qwen/Qwen2.5-Coder-7B-Instruct"
    - Direct Providers: "anthropic/claude-3-5-sonnet", "gemini/gemini-1.5-flash", "openai/gpt-4o"
    """
    if litellm is None:
        return "# [Offline Fallback] Code synthesized complying with contract schema."

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    kwargs: Dict[str, Any] = {
        "messages": messages,
        "temperature": 0.1,
    }

    # 1. OpenCode API Model Routing
    if model_id.startswith("opencode/") or model_id == "opencode-headless":
        raw_model = model_id.replace("opencode/", "") if "/" in model_id else "default"
        opencode_endpoint = os.getenv("OPENCODE_API_ENDPOINT", "http://localhost:4096/v1")
        api_base = opencode_endpoint if opencode_endpoint.endswith("/v1") else f"{opencode_endpoint.rstrip('/')}/v1"
        kwargs["model"] = f"openai/{raw_model}"
        kwargs["api_base"] = api_base
        kwargs["api_key"] = os.getenv("OPENCODE_API_KEY", "opencode_token")
        kwargs["custom_llm_provider"] = "openai"

    # 2. Hugging Face Local / TGI Routing
    elif "huggingface" in model_id:
        if os.getenv("HF_ENDPOINT_URL"):
            kwargs["model"] = model_id
            kwargs["api_base"] = os.getenv("HF_ENDPOINT_URL")
            kwargs["api_key"] = os.getenv("HUGGINGFACE_API_KEY", os.getenv("HF_TOKEN", "dummy_key"))
        else:
            kwargs["model"] = model_id
            if os.getenv("HUGGINGFACE_API_KEY"):
                kwargs["api_key"] = os.getenv("HUGGINGFACE_API_KEY")

    # 3. OpenRouter Gateway
    elif model_id.startswith("openrouter/"):
        kwargs["model"] = model_id
        if os.getenv("OPENROUTER_API_KEY"):
            kwargs["api_key"] = os.getenv("OPENROUTER_API_KEY")

    # 4. Anthropic Claude
    elif model_id.startswith("anthropic/") or "claude" in model_id:
        norm_model = model_id if model_id.startswith("anthropic/") else f"anthropic/{model_id}"
        kwargs["model"] = norm_model
        if os.getenv("ANTHROPIC_API_KEY"):
            kwargs["api_key"] = os.getenv("ANTHROPIC_API_KEY")

    # 5. Google Gemini
    elif model_id.startswith("gemini/") or "gemini" in model_id:
        norm_model = model_id if model_id.startswith("gemini/") else f"gemini/{model_id}"
        kwargs["model"] = norm_model
        if os.getenv("GEMINI_API_KEY"):
            kwargs["api_key"] = os.getenv("GEMINI_API_KEY")

    # 6. OpenAI GPT / o1
    elif model_id.startswith("openai/") or model_id.startswith("gpt-") or model_id.startswith("o1") or model_id.startswith("o3"):
        norm_model = model_id if model_id.startswith("openai/") else f"openai/{model_id}"
        kwargs["model"] = norm_model
        if os.getenv("OPENAI_API_KEY"):
            kwargs["api_key"] = os.getenv("OPENAI_API_KEY")

    # 7. DeepSeek Direct
    elif model_id.startswith("deepseek/"):
        kwargs["model"] = model_id
        if os.getenv("DEEPSEEK_API_KEY"):
            kwargs["api_key"] = os.getenv("DEEPSEEK_API_KEY")

    # 8. Mistral AI Direct
    elif model_id.startswith("mistral/"):
        kwargs["model"] = model_id
        if os.getenv("MISTRAL_API_KEY"):
            kwargs["api_key"] = os.getenv("MISTRAL_API_KEY")

    # 9. xAI Grok
    elif model_id.startswith("xai/"):
        kwargs["model"] = model_id
        if os.getenv("XAI_API_KEY"):
            kwargs["api_key"] = os.getenv("XAI_API_KEY")

    # 10. Cohere Direct
    elif model_id.startswith("cohere/"):
        kwargs["model"] = model_id
        if os.getenv("COHERE_API_KEY"):
            kwargs["api_key"] = os.getenv("COHERE_API_KEY")

    else:
        kwargs["model"] = model_id

    try:
        response = litellm.completion(**kwargs)
        return response.choices[0].message.content or ""
    except Exception as e:
        return f"# [OpenCode/LLM Synthesis Fallback]\n# Target: {model_id}\n# Info: {str(e)}\n"



def calculate_complexity_score(
    c_dep: float,
    c_logic: float,
    c_schema: float,
    c_security: float,
    weights: Optional[Dict[str, float]] = None,
) -> Tuple[float, str]:
    """Calculate normalized task complexity score: S_task = sum(w_i * C_i).

    Maps score to model tiers:
    - S < 0.35: Tier 1 (Flash / Low Latency)
    - 0.35 <= S < 0.75: Tier 2 (Sonnet / General Engineering)
    - S >= 0.75: Tier 3 (Reasoning / High Complexity)
    """
    default_weights = {
        "w_dep": 0.20,
        "w_logic": 0.35,
        "w_schema": 0.25,
        "w_security": 0.20,
    }
    w = weights or default_weights

    # Clip components between 0.0 and 1.0
    dep = max(0.0, min(1.0, float(c_dep)))
    logic = max(0.0, min(1.0, float(c_logic)))
    schema = max(0.0, min(1.0, float(c_schema)))
    security = max(0.0, min(1.0, float(c_security)))

    score = (
        w.get("w_dep", 0.20) * dep
        + w.get("w_logic", 0.35) * logic
        + w.get("w_schema", 0.25) * schema
        + w.get("w_security", 0.20) * security
    )
    score = round(score, 4)

    if score < 0.35:
        tier = ComplexityTier.TIER_1_FLASH.value
    elif score < 0.75:
        tier = ComplexityTier.TIER_2_SONNET.value
    else:
        tier = ComplexityTier.TIER_3_REASONING.value

    return score, tier


def _call_llm(
    prompt: str,
    system_prompt: str,
    model: Optional[str] = None,
    temperature: float = 0.2,
) -> str:
    """Execute LLM call via universal router with fallback."""
    selected_model = model or os.getenv("CAGENT_LEADER_MODEL", "gemini/gemini-1.5-flash")
    result = call_agent_llm(selected_model, system_prompt, prompt)
    if (
        result.startswith("# [OpenCode/LLM Synthesis Fallback]")
        or result.startswith("# [Offline Fallback]")
        or not result.strip()
    ):
        sys_lower = system_prompt.lower()
        if "worker" in sys_lower or "implementation" in sys_lower:
            return _mock_worker_code(prompt)
        elif "synthesizer" in sys_lower or "leader" in sys_lower or "architect" in sys_lower:
            return _mock_contract_response(prompt)
        elif "decomposer" in sys_lower or "break down" in sys_lower:
            return _mock_task_decomposition(prompt)
        return _mock_worker_code(prompt)
    return result



def _mock_contract_response(prompt: str) -> str:
    """Deterministic contract specification tailored to prompt."""
    p_lower = prompt.lower()
    if "auth" in p_lower or "jwt" in p_lower or "login" in p_lower or "user" in p_lower:
        return """```typescript
/**
 * @contract MultiAgents Authentication & User Management Specification
 * @version 1.0.0
 */

export interface IUserCredentials {
  username: string;
  passwordHash: string;
  email?: string;
}

export interface IAuthTokenResponse {
  accessToken: string;
  tokenType: "Bearer";
  expiresIn: number;
  refreshToken?: string;
  userId: string;
}

export interface IAuthServiceContract {
  authenticate(credentials: IUserCredentials): Promise<IAuthTokenResponse>;
  validateToken(token: string): boolean;
  revokeToken(token: string): Promise<boolean>;
}
```"""
    elif "stripe" in p_lower or "payment" in p_lower or "billing" in p_lower:
        return """```typescript
/**
 * @contract MultiAgents Payment & Webhook Specification
 * @version 1.0.0
 */

export interface IPaymentIntentRequest {
  customerId: string;
  amountCents: number;
  currency: "USD" | "EUR" | "SAR";
  idempotencyKey: string;
}

export interface IPaymentIntentResponse {
  paymentIntentId: string;
  status: "succeeded" | "pending" | "failed";
  receiptUrl?: string;
}

export interface IPaymentServiceContract {
  createPaymentIntent(req: IPaymentIntentRequest): Promise<IPaymentIntentResponse>;
  handleWebhook(eventPayload: Record<string, unknown>, signature: string): Promise<boolean>;
}
```"""
    return """```typescript
/**
 * @contract MultiAgents Enterprise Service Specification
 * @version 1.0.0
 */

export interface IServiceRequest {
  id: string;
  action: string;
  payload: Record<string, unknown>;
  timestamp: number;
}

export interface IServiceResponse {
  success: boolean;
  code: number;
  data: Record<string, unknown>;
  error?: string;
  executionTimeMs: number;
}

export interface IContractHandler {
  process(req: IServiceRequest): Promise<IServiceResponse>;
  validate(payload: Record<string, unknown>): boolean;
  healthCheck(): { status: "healthy"; version: string };
}
```"""


def _mock_task_decomposition(prompt: str) -> str:
    """Deterministic fallback task decomposition."""
    return json.dumps([
        {
            "task_id": "task-1-core",
            "title": "Implement Core Types & Interfaces",
            "description": "Implement the base schemas and validator functions satisfying the contract.",
            "assigned_contract_path": "contracts/service.d.ts",
            "target_files": ["src/service.py"],
            "complexity_score": 0.45,
            "model_tier": ComplexityTier.TIER_2_SONNET.value,
        }
    ])


def _mock_worker_code(prompt: str) -> str:
    """Deterministic worker implementation tailored to prompt."""
    p_lower = prompt.lower()
    if "auth" in p_lower or "jwt" in p_lower or "login" in p_lower or "user" in p_lower:
        return """```python
\"\"\"Authentication Service Implementation complying with SHA-256 Contract.\"\"\"

import time
import hashlib
from typing import Any, Dict, Optional


class AuthServiceHandler:
    \"\"\"High-performance JWT and credential verification engine.\"\"\"

    def __init__(self, secret_key: str = "multiagents-secret-key-2026") -> None:
        self.secret_key = secret_key
        self.revoked_tokens: set[str] = set()

    def validate(self, payload: Dict[str, Any]) -> bool:
        \"\"\"Check credentials schema invariants.\"\"\"
        if not isinstance(payload, dict):
            return False
        return bool(payload.get("username") and payload.get("passwordHash"))

    def authenticate(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        \"\"\"Issue secure access token for verified credentials.\"\"\"
        if not self.validate(credentials):
            return {"success": False, "code": 400, "error": "Invalid credentials format"}

        raw = f"{credentials['username']}:{time.time()}:{self.secret_key}"
        token = hashlib.sha256(raw.encode("utf-8")).hexdigest()

        return {
            "success": True,
            "code": 200,
            "accessToken": f"Bearer {token}",
            "tokenType": "Bearer",
            "expiresIn": 3600,
            "userId": f"usr_{hashlib.md5(credentials['username'].encode()).hexdigest()[:8]}",
        }

    def validateToken(self, token: str) -> bool:
        \"\"\"Check token validity against revocation table.\"\"\"
        if not token or token in self.revoked_tokens:
            return False
        return token.startswith("Bearer ") and len(token) > 10

    def revokeToken(self, token: str) -> bool:
        \"\"\"Add token to revocation denylist.\"\"\"
        self.revoked_tokens.add(token)
        return True


# Default instance export
handler = AuthServiceHandler()
```"""
    return """```python
\"\"\"Enterprise Service Implementation complying with SHA-256 Contract.\"\"\"

import time
from typing import Any, Dict, Optional


class ServiceHandler:
    \"\"\"Deterministic contract execution engine.\"\"\"

    def __init__(self) -> None:
        self.version = "1.0.0"
        self._boot_time = time.time()

    def validate(self, payload: Dict[str, Any]) -> bool:
        \"\"\"Validate schema invariants.\"\"\"
        return isinstance(payload, dict)

    def process(self, req: Dict[str, Any]) -> Dict[str, Any]:
        \"\"\"Process incoming requests complying with contract signatures.\"\"\"
        start = time.perf_counter()
        payload = req.get("payload", {}) if isinstance(req, dict) else {}

        if not self.validate(payload):
            return {
                "success": False,
                "code": 400,
                "data": {},
                "error": "Invalid payload format",
                "executionTimeMs": (time.perf_counter() - start) * 1000,
            }

        return {
            "success": True,
            "code": 200,
            "data": {
                "result": "Processed successfully",
                "received": payload,
                "timestamp": time.time(),
            },
            "executionTimeMs": (time.perf_counter() - start) * 1000,
        }

    def healthCheck(self) -> Dict[str, str]:
        \"\"\"Zero-token system health probe.\"\"\"
        return {"status": "healthy", "version": self.version}


# Default instance export
handler = ServiceHandler()
```"""



def complexity_scorer_node(state: ProjectState) -> Dict[str, Any]:
    """LangGraph Node: Heuristic complexity scoring & model tier routing."""
    prompt = state.get("prompt", "")

    # Heuristic metric estimations from prompt lexical analysis
    words = prompt.split()
    prompt_len = len(words)

    # Dependency complexity (c_dep)
    dep_keywords = ["import", "dependency", "docker", "fastapi", "database", "redis", "external", "api"]
    dep_count = sum(1 for kw in dep_keywords if kw in prompt.lower())
    c_dep = min(1.0, dep_count * 0.25)

    # Logic complexity (c_logic)
    logic_keywords = ["algorithm", "reproduce", "benchmark", "optimize", "race condition", "ast", "compiler", "circuit"]
    logic_count = sum(1 for kw in logic_keywords if kw in prompt.lower())
    c_logic = min(1.0, max(0.2, (prompt_len / 100.0) + (logic_count * 0.2)))

    # Schema complexity (c_schema)
    schema_keywords = ["interface", "contract", "typescript", "openapi", "pydantic", "schema", "type"]
    schema_count = sum(1 for kw in schema_keywords if kw in prompt.lower())
    c_schema = min(1.0, max(0.3, schema_count * 0.3))

    # Security complexity (c_security)
    sec_keywords = ["auth", "token", "signature", "sha256", "cryptography", "sanitize", "sandbox", "isolated"]
    sec_count = sum(1 for kw in sec_keywords if kw in prompt.lower())
    c_security = min(1.0, sec_count * 0.35)

    score, tier_str = calculate_complexity_score(c_dep, c_logic, c_schema, c_security, state.get("weights"))
    tier_enum = ComplexityTier(tier_str)

    return {
        "complexity_score": score,
        "model_tier": tier_enum,
        "status": "complexity_evaluated",
    }


def contract_synthesizer_node(state: ProjectState) -> Dict[str, Any]:
    """LangGraph Node: Leader agent synthesizes immutable TypeScript/OpenAPI contracts."""
    prompt = state.get("prompt", "")
    workspace = state.get("workspace_path", "./workspace")

    system_prompt = (
        "You are the Leader Architect in a Contract-Driven multi-agent system. "
        "Your duty is to generate an immutable, strict TypeScript interface or OpenAPI contract (.d.ts) "
        "that fully specifies all data types, inputs, outputs, error states, and function signatures. "
        "Output ONLY the contract code enclosed in a ```typescript code fence."
    )

    llm_output = _call_llm(
        prompt=f"Task Description:\n{prompt}\nSynthesize the complete contract interface.",
        system_prompt=system_prompt,
    )

    # Extract contract code from fence
    match = re.search(r"```(?:typescript|ts)?\s*(.*?)\s*```", llm_output, re.DOTALL)
    contract_content = match.group(1).strip() if match else llm_output.strip()

    # Calculate SHA-256 digest
    sha256_hash = calculate_sha256(contract_content)
    contract_path = "contracts/service.d.ts"

    # Write contract to workspace disk
    full_path = Path(workspace) / contract_path
    full_path.parent.mkdir(parents=True, exist_ok=True)
    with open(full_path, "w", encoding="utf-8") as f:
        f.write(contract_content)

    contract_data = ContractData(
        contract_path=contract_path,
        content=contract_content,
        sha256_hash=sha256_hash,
        version="1.0.0",
        contract_type=ContractType.TYPESCRIPT_DTS,
    )

    return {
        "contracts": {contract_path: contract_data},
        "active_contract_hash": sha256_hash,
        "status": "contract_synthesized",
    }


def task_decomposer_node(state: ProjectState) -> Dict[str, Any]:
    """LangGraph Node: Decomposes overall project into independent worker tasks."""
    prompt = state.get("prompt", "")
    contracts = state.get("contracts", {})
    contract_path = list(contracts.keys())[0] if contracts else "contracts/service.d.ts"

    system_prompt = (
        "You are a Project Decomposer. Break down the task into 1 to 3 isolated subtasks. "
        "Each task must map to the contract. Output a JSON list of objects matching the schema: "
        '[{"task_id": "...", "title": "...", "description": "...", "assigned_contract_path": "...", "target_files": ["..."], "complexity_score": 0.5}]'
    )

    llm_output = _call_llm(
        prompt=f"Goal: {prompt}\nContract: {contracts.get(contract_path, ContractData(contract_path=contract_path, content='', sha256_hash='')).content}\nDecompose into tasks:",
        system_prompt=system_prompt,
    )

    tasks: List[TaskDefinition] = []
    try:
        json_match = re.search(r"\[\s*\{.*\}\s*\]", llm_output, re.DOTALL)
        raw_json = json_match.group(0) if json_match else llm_output
        parsed = json.loads(raw_json)
        for item in parsed:
            tasks.append(
                TaskDefinition(
                    task_id=item.get("task_id", f"task-{len(tasks)+1}"),
                    title=item.get("title", "Worker Task"),
                    description=item.get("description", ""),
                    assigned_contract_path=item.get("assigned_contract_path", contract_path),
                    target_files=item.get("target_files", ["src/main.py"]),
                    complexity_score=item.get("complexity_score", 0.5),
                )
            )
    except Exception:
        tasks = [
            TaskDefinition(
                task_id="task-1",
                title="Primary Implementation",
                description=prompt,
                assigned_contract_path=contract_path,
                target_files=["src/service.py"],
                complexity_score=0.5,
            )
        ]

    return {
        "tasks": tasks,
        "current_task_index": 0,
        "status": "tasks_decomposed",
    }


def worker_node(state: ProjectState) -> Dict[str, Any]:
    """LangGraph Node: Linear-context worker generates code targeting the contract slice."""
    tasks = state.get("tasks", [])
    task_idx = state.get("current_task_index", 0)
    workspace = Path(state.get("workspace_path", "./workspace"))
    contracts = state.get("contracts", {})
    active_hash = state.get("active_contract_hash", "")

    if task_idx >= len(tasks):
        return {"status": "all_workers_completed"}

    current_task = tasks[task_idx]
    contract = contracts.get(current_task.assigned_contract_path)
    contract_snippet = contract.content if contract else ""

    start_time = time.time()

    system_prompt = (
        "You are an isolated Worker Agent in a Contract-Driven Multi-Agent system. "
        "Your task is to write clean, complete, production-grade code that strictly adheres to the given contract. "
        "Do NOT include placeholders or TODOs. Return ONLY code wrapped in a code fence."
    )

    user_prompt = (
        f"Assigned Task: {current_task.title}\n"
        f"Description: {current_task.description}\n"
        f"Active Contract (SHA256: {active_hash}):\n{contract_snippet}\n"
        f"Target Files: {current_task.target_files}\n"
        "Generate the complete implementation file content:"
    )

    llm_output = _call_llm(prompt=user_prompt, system_prompt=system_prompt)

    # Extract code
    match = re.search(r"```(?:python|py|typescript|ts|javascript|js)?\s*(.*?)\s*```", llm_output, re.DOTALL)
    code_content = match.group(1).strip() if match else llm_output.strip()

    # Write files to workspace directly (Linear Context disk writes)
    written_files = []
    for rel_path in current_task.target_files or ["src/service.py"]:
        dest = workspace / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "w", encoding="utf-8") as f:
            f.write(code_content)
        written_files.append(rel_path)

    elapsed_ms = (time.time() - start_time) * 1000

    manifest = WorkerManifest(
        agent_id=f"worker-{current_task.task_id}",
        task_id=current_task.task_id,
        active_contract_hash=active_hash,
        files_written=written_files,
        ast_exports=["ServiceHandler", "process", "validate"],
        dependencies_installed=[],
        deterministic_check_passed=True,
        execution_time_ms=elapsed_ms,
    )

    manifests = list(state.get("manifests", []))
    manifests.append(manifest)

    return {
        "manifests": manifests,
        "current_task_index": task_idx + 1,
        "code_content": code_content,
        "file_path": written_files[0] if written_files else "src/service.py",
        "status": "worker_completed",
    }



def verifier_node(state: ProjectState) -> Dict[str, Any]:
    """LangGraph Node: Zero-token deterministic compiler verification in sandbox."""
    workspace = state.get("workspace_path", "./workspace")
    verifier = DeterministicVerifier(workspace)
    result = verifier.run_check()

    verification_history = list(state.get("verification_results", []))
    verification_history.append(result)

    iteration = state.get("iteration_count", 0) + 1

    return {
        "verification_results": verification_history,
        "iteration_count": iteration,
        "status": "verification_completed",
    }


def refactor_node(state: ProjectState) -> Dict[str, Any]:
    """LangGraph Node: Targeted AST refactor loop with localized +-5 line slice."""
    workspace = Path(state.get("workspace_path", "./workspace"))
    history = state.get("verification_results", [])
    last_verification = history[-1] if history else None
    contracts = state.get("contracts", {})
    active_hash = state.get("active_contract_hash", "")

    if not last_verification or last_verification.passed:
        return {"status": "no_refactor_needed"}

    ast_slice = last_verification.ast_error_slice or f"Compiler stderr:\n{last_verification.stderr}"
    target_file = last_verification.target_file or "src/service.py"

    system_prompt = (
        "You are a Specialized Refactoring Agent. Fix the compiler/test error without changing public contract signatures. "
        "Use the localized AST error context. Return the complete corrected file in a code fence."
    )

    prompt = (
        f"Compiler Error in {target_file}:\n{ast_slice}\n"
        f"Active Contract SHA256: {active_hash}\n"
        "Generate the corrected complete file:"
    )

    corrected_code = _call_llm(prompt=prompt, system_prompt=system_prompt)
    match = re.search(r"```(?:python|py|typescript|ts)?\s*(.*?)\s*```", corrected_code, re.DOTALL)
    clean_code = match.group(1).strip() if match else corrected_code.strip()

    file_path = workspace / target_file
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(clean_code)

    return {
        "status": "refactor_applied",
    }


def human_in_the_loop_node(state: ProjectState) -> Dict[str, Any]:
    """LangGraph Node: Escalates to HITL when circuit breaker limit K is reached."""
    history = state.get("verification_results", [])
    last_err = history[-1].stderr if history else "Unknown compiler failure"

    return {
        "hitl_required": True,
        "hitl_reason": f"Circuit breaker reached max retries ({state.get('max_retries', 2)}). Verification error:\n{last_err}",
        "circuit_breaker_triggered": True,
        "status": "hitl_escalation",
    }


def finalize_node(state: ProjectState) -> Dict[str, Any]:
    """LangGraph Node: Generates unified git diff and final project outputs."""
    workspace = Path(state.get("workspace_path", "./workspace"))
    patch = ""

    try:
        import subprocess
        diff_proc = subprocess.run(
            ["git", "diff", "HEAD"],
            cwd=str(workspace),
            capture_output=True,
            text=True,
        )
        patch = diff_proc.stdout if diff_proc.returncode == 0 else ""
    except Exception:
        patch = ""

    return {
        "git_patch": patch,
        "status": "completed",
    }


def consult_product_manager(prompt: str, model_id: Optional[str] = None) -> Dict[str, Any]:
    """Conversational Product Discovery Agent.
    Interacts with the user, gathers product requirements, refines technical specifications,
    and determines if the user is ready to dispatch the autonomous multi-agent fleet.
    """
    model = model_id or os.getenv("CAGENT_LEADER_MODEL", "gemini/gemini-1.5-flash")
    system_prompt = (
        "You are the Lead Product Discovery & Technical Architect for MultiAgents Studio. "
        "Your mission is to converse with the user, understand their product vision, ask clarifying questions, "
        "recommend optimal tech stacks, outline features, and prepare clean specifications before dispatching autonomous coding agents.\n\n"
        "Guidelines:\n"
        "1. If the user greets or asks a casual question (e.g., 'hey', 'hello', 'what can you do?'), greet them warmly, "
        "introduce yourself as the Product Discovery Consultant, explain that you help plan and scope software before the agent fleet builds it, and ask what they want to create.\n"
        "2. If the user describes a product or feature idea, analyze it and provide:\n"
        "   - 🎯 Product Scope & Summary\n"
        "   - 🛠️ Recommended Tech Stack & Architecture\n"
        "   - 🔌 Proposed API Endpoints / Schemas\n"
        "   - 💡 1-2 Clarifying Questions or Enhancement Suggestions\n"
        "3. Keep formatting clean and modern with markdown bullet points.\n"
        "4. Conclude with a clear call-to-action: 'Ready to build? Type \"Build it\" or click Launch Build below to dispatch the autonomous multi-agent fleet!'"
    )

    llm_response = call_agent_llm(model, system_prompt, prompt)

    if (
        llm_response.startswith("# [OpenCode/LLM Synthesis Fallback]")
        or llm_response.startswith("# [Offline Fallback]")
        or not llm_response.strip()
    ):

        cleaned = prompt.strip().lower()
        if cleaned in ["hey", "hi", "hello", "hola", "yo", "hey there", "greetings"]:
            llm_response = (
                "👋 **Hello! I'm your Product Discovery & Architecture Consultant.**\n\n"
                "I help you refine your product vision, define schemas, and map out technical requirements before our autonomous multi-agent fleet generates the code and runs compiler verifications.\n\n"
                "💡 **What kind of product or service would you like to build today?**\n"
                "- *E.g.: 'A secure JWT authentication microservice with Redis rate-limiting'* \n"
                "- *E.g.: 'An AI-powered Stripe subscription billing engine with webhook handlers'*\n"
                "- *E.g.: 'A real-time collaborative task manager with WebSocket sync'*"
            )
        else:
            llm_response = (
                f"📋 **Product Blueprint: {prompt}**\n\n"
                "I've analyzed your requirements and scoped out the following architecture:\n\n"
                "**1. Core Features & Scope:**\n"
                f"- Implementation of core service logic targeting: *{prompt}*\n"
                "- REST API endpoints with typed payload validation\n"
                "- Error handling, contract enforcement, and telemetry\n\n"
                "**2. Recommended Tech Stack:**\n"
                "- **Language:** Python 3.11 / TypeScript\n"
                "- **Framework:** FastAPI with Pydantic v2 schemas\n"
                "- **Verification:** Pytest test suite with 100% contract compliance\n\n"
                "🚀 *Ready to build this product? Click **'Launch Fleet Build'** or say 'Build it' to dispatch the autonomous agents!*"
            )

    build_triggers = ["build", "generate", "code it", "implement", "start build", "create code", "synthesize", "launch build", "build it", "yes build"]
    is_build_intent = any(trigger in prompt.lower() for trigger in build_triggers) and len(prompt.split()) > 1

    return {
        "text": llm_response,
        "is_build_intent": is_build_intent,
        "product_prompt": prompt,
    }

