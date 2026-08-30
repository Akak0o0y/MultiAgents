"""E2E tests for the full LangGraph contract pipeline."""

from pathlib import Path
import pytest

from cagent.graph.pipeline import run_contract_pipeline
from cagent.graph.state import ComplexityTier


def test_full_pipeline_execution(temp_workspace: Path) -> None:
    """Test full execution of contract pipeline on temporary workspace."""
    prompt = "Create a robust rate limiter service with sliding window algorithm."
    state = run_contract_pipeline(
        prompt=prompt,
        workspace_path=str(temp_workspace),
        max_retries=2,
    )

    # 1. State assertions
    assert state is not None
    assert state["status"] in ["completed", "hitl_escalation"]
    assert state["complexity_score"] > 0.0
    assert isinstance(state["model_tier"], ComplexityTier)

    # 2. Contract verification
    assert len(state["contracts"]) >= 1
    contract_path = list(state["contracts"].keys())[0]
    contract = state["contracts"][contract_path]
    assert len(contract.sha256_hash) == 64
    assert (temp_workspace / contract_path).exists()

    # 3. Worker manifests
    assert len(state["manifests"]) >= 1
    assert state["manifests"][0].active_contract_hash == state["active_contract_hash"]

    # 4. Deterministic verification results
    assert len(state["verification_results"]) >= 1


def test_pipeline_refactor_loop(temp_workspace: Path) -> None:
    """Test pipeline properly handles verification failure and executes refactor loop."""
    prompt = "Simple service handler"
    state = run_contract_pipeline(
        prompt=prompt,
        workspace_path=str(temp_workspace),
        max_retries=1,
    )

    assert state["iteration_count"] >= 1
    assert "contracts" in state
