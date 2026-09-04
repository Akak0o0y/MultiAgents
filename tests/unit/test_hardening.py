"""Regression tests for the hardening pass over docs/concerns.md.

Each test pins a defect that previously shipped:
  1. Workspace file endpoints joined a caller-supplied path without containment,
     so `../` reached any file the server could read or write.
  2. POST /api/chat wrote arbitrary caller-supplied names into os.environ.
  3. Saving one file wrote it into three workspaces at once.
  4. The pipeline graph was encoded three times with nothing checking agreement.
  5. NODE_NAME_MAP could silently fall out of step with the registered nodes.
  6. worker_node wrote a Python test scaffold into TypeScript-only projects.
"""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cagent.graph.nodes import worker_node
from cagent.graph.pipeline import (
    LINEAR_PREFIX,
    PIPELINE_NODES,
    FallbackContractPipeline,
    initial_project_state,
)
from cagent.graph.state import ContractData, TaskDefinition
from cagent.main import NODE_NAME_MAP, app

client = TestClient(app)


# --------------------------- path containment ---------------------------


@pytest.mark.parametrize(
    "escape",
    ["../../pyproject.toml", "../outside.txt", "a/../../../etc/hosts"],
)
def test_workspace_read_rejects_traversal(tmp_path: Path, escape: str) -> None:
    """A path escaping the workspace is refused, not served."""
    res = client.get(
        "/api/workspace/file",
        params={"path": escape, "workspace_path": str(tmp_path)},
    )
    assert res.status_code == 400
    assert "outside the workspace" in res.json()["detail"]


def test_workspace_write_rejects_traversal(tmp_path: Path) -> None:
    """A write escaping the workspace is refused and creates nothing."""
    outside = tmp_path.parent / "cagent_escaped_marker.txt"
    if outside.exists():
        outside.unlink()

    res = client.post(
        "/api/workspace/file",
        json={
            "file_path": f"../{outside.name}",
            "content": "escaped",
            "workspace_path": str(tmp_path),
        },
    )
    assert res.status_code == 400
    assert not outside.exists()


def test_workspace_write_stays_in_one_workspace(tmp_path: Path) -> None:
    """A save lands in the requested workspace only.

    It used to be written into ./workspace and ./workspace_demo as well, silently
    mutating copies in unrelated projects.
    """
    res = client.post(
        "/api/workspace/file",
        json={
            "file_path": "src/generated.py",
            "content": "VALUE = 1\n",
            "workspace_path": str(tmp_path),
        },
    )
    assert res.status_code == 200
    body = res.json()

    written = tmp_path / "src" / "generated.py"
    assert written.read_text(encoding="utf-8") == "VALUE = 1\n"
    assert body["locations"] == [str(written.resolve())]


def test_workspace_listing_does_not_invent_files(tmp_path: Path) -> None:
    """An empty workspace reports an empty tree rather than four invented paths."""
    res = client.get("/api/workspace/files", params={"workspace_path": str(tmp_path)})
    assert res.status_code == 200
    assert res.json()["files"] == []


# --------------------------- environment allow-list ---------------------------


def test_chat_rejects_unlisted_environment_keys() -> None:
    """A request body cannot set arbitrary environment variables."""
    sentinel = os.environ.get("PATH")
    res = client.post(
        "/api/chat",
        json={"message": "hello", "api_keys": {"PATH": "/tmp/attacker"}},
    )
    assert res.status_code == 400
    assert "PATH" in res.json()["detail"]
    assert os.environ.get("PATH") == sentinel


def test_chat_accepts_listed_provider_keys(monkeypatch) -> None:
    """A recognised provider key is still accepted."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    res = client.post(
        "/api/chat",
        json={"message": "hello", "api_keys": {"OPENROUTER_API_KEY": "test-value"}},
    )
    assert res.status_code == 200
    assert os.environ.get("OPENROUTER_API_KEY") == "test-value"


# --------------------------- graph single-sourcing ---------------------------


def test_node_name_map_covers_every_pipeline_node() -> None:
    """Every registered graph node has a dashboard label.

    Renaming a node used to break the UI silently, because NODE_NAME_MAP was
    maintained by hand with nothing asserting it stayed in step.
    """
    missing = set(PIPELINE_NODES) - set(NODE_NAME_MAP)
    assert not missing, f"NODE_NAME_MAP is missing entries for: {sorted(missing)}"


def test_fallback_pipeline_executes_only_registered_nodes(tmp_path: Path) -> None:
    """The fallback drives the shared registry, in the documented order."""
    pipeline = FallbackContractPipeline()
    state = initial_project_state("Build a small status service", str(tmp_path))

    executed = [next(iter(chunk)) for chunk in pipeline.stream(dict(state))]

    assert executed, "fallback pipeline produced no events"
    assert set(executed) <= set(PIPELINE_NODES), "fallback ran a node the graph does not register"
    assert executed[: len(LINEAR_PREFIX)] == LINEAR_PREFIX
    assert executed[-1] in {"finalize_node", "human_in_the_loop"}


def test_fallback_invoke_and_stream_share_one_implementation() -> None:
    """invoke() and stream() both drive _run(), so they cannot drift apart."""
    assert hasattr(FallbackContractPipeline, "_run")
    import inspect

    for method in ("invoke", "stream"):
        source = inspect.getsource(getattr(FallbackContractPipeline, method))
        assert "self._run(" in source, f"{method}() no longer delegates to _run()"


# --------------------------- worker language awareness ---------------------------


def _worker_state(workspace: str, target_files: list) -> dict:
    """Minimal ProjectState for a single worker task."""
    state = initial_project_state("build a chess board renderer", workspace)
    state["contracts"] = {
        "contracts/service.d.ts": ContractData(
            contract_path="contracts/service.d.ts",
            content="export interface IService {}",
            sha256_hash="a" * 64,
        )
    }
    state["active_contract_hash"] = "a" * 64
    state["tasks"] = [
        TaskDefinition(
            task_id="task-hardening",
            title="Hardening task",
            description="Implement the contract slice",
            assigned_contract_path="contracts/service.d.ts",
            target_files=target_files,
        )
    ]
    return state


def test_no_python_scaffold_for_typescript_only_task(tmp_path: Path) -> None:
    """A TypeScript project does not receive a Python test importing src.service."""
    worker_node(_worker_state(str(tmp_path), ["src/types/Position.ts", "src/engine/Board.ts"]))
    assert not (tmp_path / "tests" / "test_service.py").exists()


def test_python_task_still_gets_scaffold(tmp_path: Path) -> None:
    """A Python task keeps the zero-token scaffold it relies on."""
    worker_node(_worker_state(str(tmp_path), ["src/service.py"]))
    assert (tmp_path / "tests" / "test_service.py").is_file()


def test_existing_test_suite_is_not_clobbered(tmp_path: Path) -> None:
    """A second run must not erase tests already present."""
    existing = tmp_path / "tests" / "test_service.py"
    existing.parent.mkdir(parents=True, exist_ok=True)
    existing.write_text("# handwritten suite\n", encoding="utf-8")

    worker_node(_worker_state(str(tmp_path), ["src/service.py"]))

    assert existing.read_text(encoding="utf-8") == "# handwritten suite\n"
