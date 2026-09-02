"""Unit tests for RulesEngine and RepoMapGenerator."""

import pytest
from pathlib import Path
from cagent.rules.engine import RepoMapGenerator, RulesEngine


def test_rules_engine_discovery(tmp_path: Path):
    """Verify RulesEngine auto-discovers .cursorrules and .agentrules."""
    cursor_rules = tmp_path / ".cursorrules"
    cursor_rules.write_text("Rule 1: Always format code with black.\n", encoding="utf-8")

    agent_rules = tmp_path / ".agentrules"
    agent_rules.write_text("Rule 2: Never modify generated d.ts files.\n", encoding="utf-8")

    engine = RulesEngine(workspace_path=str(tmp_path))
    rules = engine.discover_rules()

    assert len(rules) == 2
    rule_names = [r["name"] for r in rules]
    assert ".cursorrules" in rule_names
    assert ".agentrules" in rule_names

    prompt_inj = engine.get_unified_rules_prompt()
    assert "<active_project_rules>" in prompt_inj
    assert "Rule 1: Always format code" in prompt_inj


def test_repomap_generator(tmp_path: Path):
    """Verify RepoMapGenerator extracts AST skeletons from Python and TypeScript files."""
    py_file = tmp_path / "service.py"
    py_file.write_text(
        "class PaymentService:\n"
        "    def process_transaction(self, amount, currency):\n"
        "        pass\n"
        "def helper_func(x):\n"
        "    return x\n",
        encoding="utf-8",
    )

    ts_file = tmp_path / "service.d.ts"
    ts_file.write_text(
        "export interface UserContract {\n  id: string;\n}\n",
        encoding="utf-8",
    )

    generator = RepoMapGenerator(workspace_path=str(tmp_path))
    repo_map = generator.generate_repo_map()

    assert "<repo_map>" in repo_map
    assert "class PaymentService:" in repo_map
    assert "def process_transaction(self, amount, currency)" in repo_map
    assert "export interface UserContract" in repo_map
    assert "</repo_map>" in repo_map
