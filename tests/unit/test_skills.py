"""Unit tests for MultiAgents Add-On Skills subsystem: BaseSkill, ClaudeMemSkill, ECCSkill, SkillRegistry."""

import os
from pathlib import Path
import pytest

from cagent.skills.base import BaseSkill
from cagent.skills.claude_mem import ClaudeMemSkill
from cagent.skills.ecc import ECCSkill
from cagent.skills.registry import SkillRegistry


def test_skill_registry_singleton():
    """Verify registry singleton and default registered skills."""
    registry = SkillRegistry.get_instance()
    skills = registry.list_skills()
    names = [s["name"] for s in skills]

    assert "claude-mem" in names
    assert "ecc" in names


def test_claude_mem_persistence(tmp_path: Path):
    """Verify claude-mem stores and searches episodic memories."""
    mem_skill = ClaudeMemSkill(memory_dir=str(tmp_path))

    # 1. Initially empty
    assert len(mem_skill.load_memories(tmp_path)) == 0

    # 2. Save a memory
    mem_skill.save_memory(
        tmp_path,
        {
            "task": "Create chess game engine",
            "outcome": "success",
            "learnings": "Use ChessGameHandler with legal move validation.",
        },
    )

    memories = mem_skill.load_memories(tmp_path)
    assert len(memories) == 1
    assert memories[0]["task"] == "Create chess game engine"

    # 3. Search memories
    results = mem_skill.search_memories("chess move engine", tmp_path)
    assert len(results) >= 1
    assert "ChessGameHandler" in results[0]["learnings"]


def test_ecc_error_correction_and_ast_repair(tmp_path: Path):
    """Verify ECC skill fixes unexported handlers, unescaped newlines, and missing imports."""
    ecc_skill = ECCSkill()

    broken_code = """class AwesomeService:
    def process(self, req: Dict[str, Any]) -> List[str]:
        return "\n".join(["a", "b"])
"""

    repaired_code, fixes = ecc_skill.audit_and_repair_python_ast(broken_code)

    assert "handler = AwesomeService()" in repaired_code
    assert 'return "\\n".join' in repaired_code or 'return "\n".join' not in repaired_code
    assert "from typing import" in repaired_code


def test_skills_lifecycle_dispatch(tmp_path: Path):
    """Verify SkillRegistry dispatches pipeline lifecycle hooks cleanly."""
    registry = SkillRegistry.get_instance()

    # Dispatch pipeline start
    context = registry.dispatch_pipeline_start("Build web dashboard", tmp_path)
    assert isinstance(context, dict)

    # Dispatch contract synthesis
    contract = registry.dispatch_contract_synthesis("Build web dashboard", "interface ITest {}", tmp_path)
    assert "export interface" in contract or "interface" in contract

    # Dispatch code generation
    sample_code = "class TestHandler:\n    def validate(self, payload: Dict): pass\n"
    guarded_code = registry.dispatch_code_generation("Build web dashboard", sample_code, "src/service.py", tmp_path)
    assert "handler = TestHandler()" in guarded_code
