"""Unit tests for P1 & P2 enterprise superchargers: MCTS, Security Gate, DPO Exporter, Visual Verifier, LSP."""

import asyncio
import os
from pathlib import Path
import pytest

from cagent.graph.verifier import run_security_scan, run_deterministic_checks, DeterministicVerifier
from cagent.graph.mcts_engine import MCTSBranchingEngine, SpeculativeBranch
from cagent.benchmarks.dataset_exporter import DatasetDistillationExporter
from cagent.sandbox.visual_verifier import VisualPlaywrightVerifier


def test_zero_token_security_scanner(tmp_path: Path):
    """Verify Semgrep / Bandit static security scanner executes without errors."""
    sample_file = tmp_path / "app.py"
    sample_file.write_text("print('Safe script')", encoding="utf-8")

    passed, errors = run_security_scan(str(tmp_path))
    assert isinstance(passed, bool)
    assert isinstance(errors, list)


def test_deterministic_verifier_security_integration(tmp_path: Path):
    """Test DeterministicVerifier with security scan method."""
    verifier = DeterministicVerifier(str(tmp_path))
    passed, errors = verifier.run_security_scan()
    assert isinstance(passed, bool)
    assert isinstance(errors, list)


def test_mcts_branching_engine(tmp_path: Path):
    """Test MCTS speculative branch creation, evaluation, and winning branch selection."""
    async def _run_test():
        engine = MCTSBranchingEngine(max_branches=3)

        branch1 = SpeculativeBranch(
            branch_id="b1",
            strategy_name="concise_ast",
            prompt_modifier="minimal edits",
            files_written=["app.py"],
        )
        branch2 = SpeculativeBranch(
            branch_id="b2",
            strategy_name="defensive_robust",
            prompt_modifier="defensive guards",
            files_written=["app.py"],
        )

        app_file = tmp_path / "app.py"
        app_file.write_text("def hello(): return 'world'\n", encoding="utf-8")

        evaluated_b1 = await engine.evaluate_branch(branch1, str(tmp_path))
        evaluated_b2 = await engine.evaluate_branch(branch2, str(tmp_path))

        assert evaluated_b1.composite_score >= 0.0
        assert evaluated_b2.composite_score >= 0.0

        winner = await engine.select_and_merge_winning_branch([evaluated_b1, evaluated_b2], str(tmp_path))
        assert winner is not None
        assert winner.branch_id in ["b1", "b2"]

    asyncio.run(_run_test())


def test_dataset_distillation_exporter(tmp_path: Path):
    """Test DPO and SFT dataset sample generation and serialization."""
    exporter = DatasetDistillationExporter(export_dir=str(tmp_path))

    prompt = "Create JWT token generator"
    contract = "interface IAuth { generateToken(): string; }"
    chosen = {"code": "def generateToken(): return 'jwt.token.here'", "score": 0.98}
    rejected = {"code": "def generateToken(): pass", "score": 0.10}

    exporter.log_dpo_pair(prompt, contract, chosen, rejected)
    exporter.log_sft_sample(prompt, contract, chosen["code"], ["generateToken"])

    assert (tmp_path / "cagent_dpo_pairs.jsonl").exists()
    assert (tmp_path / "cagent_sft_traces.jsonl").exists()

    dpo_content = (tmp_path / "cagent_dpo_pairs.jsonl").read_text(encoding="utf-8")
    assert "dpo_" in dpo_content
    assert "jwt.token.here" in dpo_content


def test_visual_verifier_graceful_handling():
    """Verify VisualPlaywrightVerifier handles offline/mock scenarios safely."""
    async def _run_test():
        verifier = VisualPlaywrightVerifier(target_url="http://127.0.0.1:9999/nonexistent")
        passed, errors, metrics = await verifier.run_visual_audit(screenshot_path="./scratch/test_audit.png")
        assert isinstance(passed, bool)
        assert isinstance(errors, list)
        assert isinstance(metrics, dict)

    asyncio.run(_run_test())
