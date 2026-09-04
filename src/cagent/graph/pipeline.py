"""LangGraph pipeline compilation and runner for contract-agent."""

import uuid
from collections.abc import Callable, Generator
from typing import Any

try:
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.graph import END, StateGraph
    HAS_LANGGRAPH = True
except ImportError:
    HAS_LANGGRAPH = False
    MemorySaver = None
    END = "__END__"
    StateGraph = None

from cagent.graph.nodes import (
    complexity_scorer_node,
    contract_synthesizer_node,
    finalize_node,
    human_in_the_loop_node,
    refactor_node,
    task_decomposer_node,
    verifier_node,
    worker_node,
)
from cagent.graph.state import ComplexityTier, ProjectState

# Single registry of graph nodes, shared by the LangGraph build and the built-in
# fallback. The graph used to be spelled out three separate times — once in the
# StateGraph wiring and twice more inside the fallback's invoke() and stream() —
# so reordering a node meant three edits and nothing checked that they agreed.
PIPELINE_NODES: dict[str, Callable[[ProjectState], dict[str, Any]]] = {
    "complexity_scorer": complexity_scorer_node,
    "contract_synthesizer": contract_synthesizer_node,
    "task_decomposer": task_decomposer_node,
    "worker_node": worker_node,
    "verifier_node": verifier_node,
    "refactor_node": refactor_node,
    "human_in_the_loop": human_in_the_loop_node,
    "finalize_node": finalize_node,
}

# The unconditional head of the graph, in execution order.
LINEAR_PREFIX: list[str] = ["complexity_scorer", "contract_synthesizer", "task_decomposer"]


def should_continue_workers(state: ProjectState) -> str:
    """Route between executing next worker task or advancing to sandbox verification."""
    tasks = state.get("tasks", [])
    idx = state.get("current_task_index", 0)
    if idx < len(tasks):
        return "worker_node"
    return "verifier_node"


def route_verification_outcome(state: ProjectState) -> str:
    """Evaluate zero-token verification outcome and RFC circuit breaker bound K <= 2."""
    history = state.get("verification_results", [])
    if not history:
        return "finalize_node"

    latest = history[-1]
    if latest.passed:
        return "finalize_node"

    iteration = state.get("iteration_count", 0)
    max_retries = state.get("max_retries", 2)

    if iteration <= max_retries:
        return "refactor_node"
    return "human_in_the_loop_node"


class FallbackContractPipeline:
    """Built-in state machine executing the contract graph if LangGraph is not installed.

    `invoke()` and `stream()` both drive the single `_run()` generator, so the two
    entry points cannot drift from each other, and `_run()` dispatches exclusively
    through `PIPELINE_NODES` so it cannot drift from the LangGraph build either.
    """

    def _run(
        self, initial_state: ProjectState
    ) -> Generator[tuple[str, dict[str, Any], ProjectState], None, None]:
        """Execute the graph, yielding (node_name, node_output, running_state)."""
        state = dict(initial_state)

        # 1-3. Complexity scorer -> contract synthesizer -> task decomposer
        for name in LINEAR_PREFIX:
            out = PIPELINE_NODES[name](state)
            state.update(out)
            yield name, out, state

        # 4. Worker loop
        while should_continue_workers(state) == "worker_node":
            out = PIPELINE_NODES["worker_node"](state)
            state.update(out)
            yield "worker_node", out, state

        # 5. Verifier and refactor circuit-breaker loop
        while True:
            out = PIPELINE_NODES["verifier_node"](state)
            state.update(out)
            yield "verifier_node", out, state

            route = route_verification_outcome(state)
            if route == "finalize_node":
                out = PIPELINE_NODES["finalize_node"](state)
                state.update(out)
                yield "finalize_node", out, state
                return
            if route == "refactor_node":
                out = PIPELINE_NODES["refactor_node"](state)
                state.update(out)
                yield "refactor_node", out, state
            else:
                out = PIPELINE_NODES["human_in_the_loop"](state)
                state.update(out)
                yield "human_in_the_loop", out, state
                return

    def invoke(
        self, initial_state: ProjectState, config: dict[str, Any] | None = None
    ) -> ProjectState:
        final_state: ProjectState = dict(initial_state)
        for _name, _out, state in self._run(initial_state):
            final_state = state
        return final_state

    def stream(
        self, initial_state: ProjectState, config: dict[str, Any] | None = None
    ) -> Generator[dict[str, dict[str, Any]], None, None]:
        for name, out, _state in self._run(initial_state):
            yield {name: out}


def create_contract_pipeline(checkpointer: Any | None = None) -> Any:
    """Build and compile the LangGraph contract-driven state graph with fallback."""
    if not HAS_LANGGRAPH:
        return FallbackContractPipeline()

    graph = StateGraph(ProjectState)

    # Registered from the shared registry so both implementations expose exactly
    # the same node names.
    for node_name, node_fn in PIPELINE_NODES.items():
        graph.add_node(node_name, node_fn)

    # Set Entry Point
    graph.set_entry_point(LINEAR_PREFIX[0])

    # Linear Pipeline Edges
    graph.add_edge("complexity_scorer", "contract_synthesizer")
    graph.add_edge("contract_synthesizer", "task_decomposer")
    graph.add_edge("task_decomposer", "worker_node")

    # Worker Loop Conditional Edge
    graph.add_conditional_edges(
        "worker_node",
        should_continue_workers,
        {
            "worker_node": "worker_node",
            "verifier_node": "verifier_node",
        },
    )

    # Verification & Circuit Breaker Conditional Edges
    graph.add_conditional_edges(
        "verifier_node",
        route_verification_outcome,
        {
            "finalize_node": "finalize_node",
            "refactor_node": "refactor_node",
            "human_in_the_loop_node": "human_in_the_loop",
        },
    )

    # Refactor Loop Edge back to Verifier
    graph.add_edge("refactor_node", "verifier_node")

    # Termination Edges
    graph.add_edge("human_in_the_loop", END)
    graph.add_edge("finalize_node", END)

    saver = checkpointer or MemorySaver()
    return graph.compile(checkpointer=saver)


def initial_project_state(
    prompt: str,
    workspace_path: str = "./workspace",
    max_retries: int = 2,
    thread_id: str | None = None,
) -> ProjectState:
    """Build a fully populated starting state.

    Shared by the CLI runner and the HTTP server so the two entry points cannot
    seed different state shapes.
    """
    return {
        "prompt": prompt,
        "workspace_path": workspace_path,
        "max_retries": max_retries,
        "thread_id": thread_id or str(uuid.uuid4()),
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
        "code_content": "",
        "file_path": "",
        "hitl_required": False,
        "hitl_reason": None,
        "git_patch": None,
        "status": "initialized",
        "error": None,
    }


def run_contract_pipeline(
    prompt: str,
    workspace_path: str = "./workspace",
    max_retries: int = 2,
    thread_id: str | None = None,
) -> ProjectState:
    """Synchronously execute the contract pipeline to completion."""
    app = create_contract_pipeline()
    session_id = thread_id or str(uuid.uuid4())

    initial_state = initial_project_state(
        prompt=prompt,
        workspace_path=workspace_path,
        max_retries=max_retries,
        thread_id=session_id,
    )

    config = {"configurable": {"thread_id": session_id}}
    result_state = app.invoke(initial_state, config=config)
    return result_state
