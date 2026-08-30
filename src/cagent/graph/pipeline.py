"""LangGraph pipeline compilation and runner for contract-agent."""

import uuid
from typing import Any, Dict, Generator, Optional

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
    """Built-in state machine executing the contract graph if LangGraph is not installed."""

    def invoke(self, initial_state: ProjectState, config: Optional[Dict[str, Any]] = None) -> ProjectState:
        state = dict(initial_state)

        # 1. Complexity Scorer
        out1 = complexity_scorer_node(state)
        state.update(out1)

        # 2. Contract Synthesizer
        out2 = contract_synthesizer_node(state)
        state.update(out2)

        # 3. Task Decomposer
        out3 = task_decomposer_node(state)
        state.update(out3)

        # 4. Worker Loop
        while True:
            action = should_continue_workers(state)
            if action == "worker_node":
                out_w = worker_node(state)
                state.update(out_w)
            else:
                break

        # 5. Verifier & Refactor Circuit Breaker Loop
        while True:
            out_v = verifier_node(state)
            state.update(out_v)

            route = route_verification_outcome(state)
            if route == "finalize_node":
                out_f = finalize_node(state)
                state.update(out_f)
                break
            elif route == "refactor_node":
                out_r = refactor_node(state)
                state.update(out_r)
            else:  # human_in_the_loop_node
                out_h = human_in_the_loop_node(state)
                state.update(out_h)
                break

        return state

    def stream(
        self, initial_state: ProjectState, config: Optional[Dict[str, Any]] = None
    ) -> Generator[Dict[str, Dict[str, Any]], None, None]:
        state = dict(initial_state)

        # 1. Complexity Scorer
        out1 = complexity_scorer_node(state)
        state.update(out1)
        yield {"complexity_scorer": out1}

        # 2. Contract Synthesizer
        out2 = contract_synthesizer_node(state)
        state.update(out2)
        yield {"contract_synthesizer": out2}

        # 3. Task Decomposer
        out3 = task_decomposer_node(state)
        state.update(out3)
        yield {"task_decomposer": out3}

        # 4. Worker Loop
        while True:
            action = should_continue_workers(state)
            if action == "worker_node":
                out_w = worker_node(state)
                state.update(out_w)
                yield {"worker_node": out_w}
            else:
                break

        # 5. Verifier & Refactor Circuit Breaker Loop
        while True:
            out_v = verifier_node(state)
            state.update(out_v)
            yield {"verifier_node": out_v}

            route = route_verification_outcome(state)
            if route == "finalize_node":
                out_f = finalize_node(state)
                state.update(out_f)
                yield {"finalize_node": out_f}
                break
            elif route == "refactor_node":
                out_r = refactor_node(state)
                state.update(out_r)
                yield {"refactor_node": out_r}
            else:
                out_h = human_in_the_loop_node(state)
                state.update(out_h)
                yield {"human_in_the_loop": out_h}
                break


def create_contract_pipeline(checkpointer: Optional[Any] = None) -> Any:
    """Build and compile the LangGraph contract-driven state graph with fallback."""
    if not HAS_LANGGRAPH:
        return FallbackContractPipeline()

    graph = StateGraph(ProjectState)

    # Register Nodes
    graph.add_node("complexity_scorer", complexity_scorer_node)
    graph.add_node("contract_synthesizer", contract_synthesizer_node)
    graph.add_node("task_decomposer", task_decomposer_node)
    graph.add_node("worker_node", worker_node)
    graph.add_node("verifier_node", verifier_node)
    graph.add_node("refactor_node", refactor_node)
    graph.add_node("human_in_the_loop", human_in_the_loop_node)
    graph.add_node("finalize_node", finalize_node)

    # Set Entry Point
    graph.set_entry_point("complexity_scorer")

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


def run_contract_pipeline(
    prompt: str,
    workspace_path: str = "./workspace",
    max_retries: int = 2,
    thread_id: Optional[str] = None,
) -> ProjectState:
    """Synchronously execute the contract pipeline to completion."""
    app = create_contract_pipeline()
    session_id = thread_id or str(uuid.uuid4())

    initial_state: ProjectState = {
        "prompt": prompt,
        "workspace_path": workspace_path,
        "max_retries": max_retries,
        "thread_id": session_id,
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
        "status": "initialized",
        "error": None,
    }

    config = {"configurable": {"thread_id": session_id}}
    result_state = app.invoke(initial_state, config=config)
    return result_state
