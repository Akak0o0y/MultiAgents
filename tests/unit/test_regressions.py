"""Regression tests for defects fixed in the contract pipeline.

Each test pins behaviour that previously shipped broken:
  1. Workers wrote one shared response to every target file.
  2. The ECC skill rewrote contract prose and skipped non-interface declarations.
  3. docker-compose referenced an undefined service.
  4. Security scanners failed silently and reported a clean pass.
"""

import re
import subprocess
from pathlib import Path

import pytest

from cagent.graph.nodes import worker_node
from cagent.graph.state import ComplexityTier, ContractData, TaskDefinition
from cagent.graph.verifier import run_security_scan
from cagent.skills.ecc import ECCSkill

REPO_ROOT = Path(__file__).resolve().parents[2]


def _worker_state(workspace: str, target_files: list) -> dict:
    """Build a minimal ProjectState for a single worker task."""
    task = TaskDefinition(
        task_id="task-regression",
        title="Regression task",
        description="Implement the contract slice",
        assigned_contract_path="contracts/service.d.ts",
        target_files=target_files,
    )
    return {
        "prompt": "build a chess game",
        "workspace_path": workspace,
        "max_retries": 2,
        "thread_id": "regression",
        "complexity_score": 0.5,
        "model_tier": ComplexityTier.TIER_2_SONNET,
        "weights": {},
        "contracts": {
            "contracts/service.d.ts": ContractData(
                contract_path="contracts/service.d.ts",
                content="export interface IService {}",
                sha256_hash="a" * 64,
            )
        },
        "active_contract_hash": "a" * 64,
        "tasks": [task],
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


def test_worker_writes_distinct_content_per_target_file(tmp_path: Path) -> None:
    """Each target file gets its own generation pass, not one shared response."""
    targets = ["src/types/Position.ts", "src/types/Move.ts", "src/engine/ChessEngine.ts"]
    worker_node(_worker_state(str(tmp_path), targets))

    contents = [(tmp_path / t).read_text(encoding="utf-8") for t in targets]
    for target, content in zip(targets, contents, strict=True):
        assert content.strip(), f"{target} was written empty"
    assert len(set(contents)) == len(targets), "target files still share identical content"


def test_worker_respects_target_file_language(tmp_path: Path) -> None:
    """A TypeScript target must not receive Python source or Python repairs."""
    worker_node(_worker_state(str(tmp_path), ["src/types/Position.ts", "src/service.py"]))

    ts_source = (tmp_path / "src/types/Position.ts").read_text(encoding="utf-8")
    assert "from typing import" not in ts_source
    assert "handler = " not in ts_source
    assert "export" in ts_source

    py_source = (tmp_path / "src/service.py").read_text(encoding="utf-8")
    compile(py_source, "service.py", "exec")


def test_ecc_exports_declarations_without_corrupting_prose() -> None:
    """Contract prose stays intact while real declarations gain `export`."""
    contract = (
        "/**\n"
        " * The AI opponent implements this interface to provide move suggestions.\n"
        " */\n"
        "// interface Bar mentioned in a line comment\n"
        "enum Color {\n  WHITE = 'WHITE',\n}\n\n"
        "interface Position {\n  type: PieceType;\n}\n\n"
        "export interface Already {}\n\n"
        "type Square = string;\n"
    )
    result = ECCSkill().export_top_level_declarations(contract)

    # Prose and comments are untouched.
    assert "implements this interface to provide" in result
    assert "// interface Bar mentioned in a line comment" in result
    # Real declarations are exported exactly once.
    assert "export enum Color" in result
    assert "export interface Position" in result
    assert "export type Square" in result
    assert "export export" not in result
    # Nested members are not treated as declarations.
    assert "  type: PieceType;" in result


def test_ecc_skips_python_repair_for_typescript_targets() -> None:
    """Python AST repair must not run against TypeScript sources."""
    skill = ECCSkill()
    ts_code = "export class Board {\n  reset(): void {}\n}\n"
    unchanged = skill.on_code_generation("build", ts_code, "src/Board.ts", Path("."))
    assert unchanged == ts_code

    py_code = "class Board:\n    def reset(self): pass\n"
    repaired = skill.on_code_generation("build", py_code, "src/board.py", Path("."))
    assert "handler = Board()" in repaired


def test_security_scanner_failure_is_reported_not_swallowed(tmp_path: Path, monkeypatch) -> None:
    """A scanner that produces no output must warn instead of implying a clean pass."""
    (tmp_path / "app.py").write_text("print('hi')\n", encoding="utf-8")

    class _EmptyResult:
        stdout = ""
        stderr = "semgrep exploded"
        returncode = 2

    monkeypatch.setattr(
        "cagent.graph.verifier.subprocess.run",
        lambda *args, **kwargs: _EmptyResult(),
    )

    with pytest.warns(RuntimeWarning, match="did not complete"):
        passed, errors = run_security_scan(str(tmp_path))

    # Coverage gaps are reported as warnings, never as fabricated findings.
    assert isinstance(passed, bool)
    assert errors == []


def test_security_scanner_timeout_is_reported(tmp_path: Path, monkeypatch) -> None:
    """A timed-out scanner is surfaced rather than silently skipped."""
    (tmp_path / "app.py").write_text("print('hi')\n", encoding="utf-8")

    def _timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="semgrep", timeout=1)

    monkeypatch.setattr("cagent.graph.verifier.subprocess.run", _timeout)

    with pytest.warns(RuntimeWarning, match="timed out"):
        run_security_scan(str(tmp_path))


def test_docker_compose_depends_on_resolves() -> None:
    """Every depends_on target must name a service defined in the file."""
    compose = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    services = set(re.findall(r"^  ([A-Za-z0-9_-]+):", compose, re.MULTILINE))
    blocks = re.findall(r"depends_on:\s*\n((?:\s+- .+\n)+)", compose)
    referenced = {
        line.strip().lstrip("-").strip()
        for block in blocks
        for line in block.strip().splitlines()
    }

    assert services, "no services parsed from docker-compose.yml"
    assert referenced <= services, f"undefined services referenced: {referenced - services}"


def test_semgrep_opt_in_is_reported_when_disabled(tmp_path: Path, monkeypatch) -> None:
    """Semgrep is off by default, but its absence is announced, not hidden."""
    monkeypatch.delenv("CAGENT_ENABLE_SEMGREP", raising=False)
    called = {"semgrep": False}
    monkeypatch.setattr(
        "cagent.graph.verifier._run_semgrep",
        lambda *args, **kwargs: called.__setitem__("semgrep", True),
    )

    with pytest.warns(RuntimeWarning, match="CAGENT_ENABLE_SEMGREP"):
        run_security_scan(str(tmp_path))

    assert called["semgrep"] is False

    monkeypatch.setenv("CAGENT_ENABLE_SEMGREP", "1")
    run_security_scan(str(tmp_path))
    assert called["semgrep"] is True


def test_bandit_detects_real_vulnerability(tmp_path: Path) -> None:
    """The always-on local scanner still catches a genuine defect."""
    (tmp_path / "vuln.py").write_text(
        "import subprocess\ndef run(cmd):\n    return subprocess.call(cmd, shell=True)\n",
        encoding="utf-8",
    )

    passed, errors = run_security_scan(str(tmp_path))

    assert passed is False
    assert any("shell=True" in e for e in errors), errors
