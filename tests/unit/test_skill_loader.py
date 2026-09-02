"""Unit tests for SKILL.md and plugin loader."""

import pytest
from pathlib import Path
from cagent.skills.loader import SkillLoader
from cagent.skills.registry import SkillRegistry


def test_skill_loader_markdown_parsing(tmp_path: Path):
    """Verify SkillLoader parses YAML frontmatter and markdown instructions."""
    skill_dir = tmp_path / ".agents" / "skills" / "deploy_guard"
    skill_dir.mkdir(parents=True)
    skill_file = skill_dir / "SKILL.md"

    skill_file.write_text(
        "---\n"
        "name: deploy_guard\n"
        "description: Automated pre-deployment verification check\n"
        "version: 2.0.0\n"
        "---\n\n"
        "# Deploy Guard Instructions\n"
        "Always verify contract SHA256 and run zero-token tests before deployment.\n",
        encoding="utf-8",
    )

    loader = SkillLoader(workspace_path=str(tmp_path))
    loaded = loader.discover_and_register_all()

    assert len(loaded) >= 1
    assert loaded[0]["name"] == "deploy_guard"
    assert loaded[0]["version"] == "2.0.0"

    # Verify registered in SkillRegistry
    skill = SkillRegistry.get_instance().get_skill("deploy_guard")
    assert skill is not None
    assert "Deploy Guard Instructions" in getattr(skill, "instructions", "")
