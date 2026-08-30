"""Speculative Monte Carlo Tree Search (MCTS) Parallel Sandbox Branching."""

import asyncio
from dataclasses import dataclass, field
import os
from pathlib import Path
import time
from typing import Any, Dict, List, Optional

from cagent.graph.verifier import run_deterministic_checks
from cagent.sandbox.base import SandboxEnvironment


@dataclass
class SpeculativeBranch:
    """Represents a speculative implementation candidate in an isolated worktree."""

    branch_id: str
    strategy_name: str
    prompt_modifier: str
    files_written: List[str] = field(default_factory=list)
    pass_rate: float = 0.0
    execution_time_sec: float = 0.0
    ast_lines_count: int = 0
    composite_score: float = 0.0
    verification_passed: bool = False
    errors: List[str] = field(default_factory=list)


class MCTSBranchingEngine:
    """Forks sandbox execution into parallel candidate branches and selects the winning patch.

    Composite Reward Formula:
        Score = 0.45 * PassRate + 0.30 * SpeedScore + 0.25 * ASTCompactness
    """

    DEFAULT_STRATEGIES = [
        {
            "name": "concise_ast",
            "prompt": "Prioritize minimal AST edits, strict type guards, and pure idempotent functions.",
        },
        {
            "name": "defensive_robust",
            "prompt": "Prioritize thorough input validation, boundary checking, and granular error handling.",
        },
        {
            "name": "high_throughput_async",
            "prompt": "Prioritize asynchronous non-blocking I/O, vectorized operations, and memory efficiency.",
        },
    ]

    def __init__(self, sandbox: Optional[SandboxEnvironment] = None, max_branches: int = 3):
        self.sandbox = sandbox
        self.max_branches = max_branches

    async def create_worktree(self, branch_id: str, base_dir: str = "./workspace") -> str:
        """Create an isolated worktree directory for speculative exploration."""
        worktree_path = f"{base_dir}_branch_{branch_id}"
        if self.sandbox:
            await self.sandbox.exec_cmd(f"mkdir -p {worktree_path}")
        else:
            Path(worktree_path).mkdir(parents=True, exist_ok=True)
        return worktree_path

    async def evaluate_branch(
        self,
        branch: SpeculativeBranch,
        workspace_dir: str,
    ) -> SpeculativeBranch:
        """Evaluate a branch against deterministic compiler, test, and security gates."""
        start_t = time.perf_counter()

        # 1. Execute deterministic compiler, pytest, and security checks
        passed, errors = run_deterministic_checks(workspace_dir)
        elapsed = time.perf_counter() - start_t

        # 2. Count AST Line Complexity
        lines_count = 0
        for fpath in branch.files_written:
            full_path = Path(workspace_dir) / fpath.lstrip("/")
            try:
                if full_path.exists():
                    with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                        lines_count += len(f.readlines())
            except Exception:
                pass

        branch.execution_time_sec = elapsed
        branch.ast_lines_count = lines_count
        branch.verification_passed = passed
        branch.errors = errors
        branch.pass_rate = 1.0 if passed else max(0.0, 1.0 - (len(errors) * 0.2))

        # 3. Calculate Composite Reward Score
        # Speed reward: Normalized (shorter execution is better, baseline 5.0s)
        speed_score = max(0.0, min(1.0, 1.0 - (elapsed / 5.0)))
        # Compactness reward: Normalized (fewer unnecessary lines)
        compactness_score = max(0.0, min(1.0, 1.0 - (lines_count / 500.0))) if lines_count > 0 else 0.5

        if passed:
            branch.composite_score = round(
                (0.45 * branch.pass_rate) + (0.30 * speed_score) + (0.25 * compactness_score), 4
            )
        else:
            branch.composite_score = round(0.10 * branch.pass_rate, 4)

        return branch

    async def select_and_merge_winning_branch(
        self,
        branches: List[SpeculativeBranch],
        target_workspace: str,
    ) -> Optional[SpeculativeBranch]:
        """Picks the branch with the highest composite score and applies it to the main workspace."""
        valid_branches = [b for b in branches if b.verification_passed]
        candidates = valid_branches if valid_branches else branches

        if not candidates:
            return None

        # Sort descending by composite score
        winning_branch = sorted(candidates, key=lambda b: b.composite_score, reverse=True)[0]
        return winning_branch
