"""Dynamic file-based Skill and Plugin Loader supporting SKILL.md and plugin.json."""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from cagent.skills.base import BaseSkill
from cagent.skills.registry import SkillRegistry


class CustomMarkdownSkill(BaseSkill):
    """Dynamic skill loaded from a SKILL.md definition."""

    def __init__(self, name: str, description: str, instructions: str, metadata: Dict[str, Any], file_path: Path) -> None:
        super().__init__(name=name, description=description, version=metadata.get("version", "1.0.0"))
        self.instructions = instructions
        self.metadata = metadata
        self.file_path = file_path

    def on_pipeline_start(self, prompt: str, workspace: Path) -> Dict[str, Any]:
        """Inject skill instructions into prompt context."""
        if not self.enabled:
            return {}
        return {
            f"skill_{self.name}_instructions": self.instructions,
            f"skill_{self.name}_active": True,
        }

    def on_contract_synthesis(self, prompt: str, contract_content: str, workspace: Path) -> str:
        return contract_content

    def on_code_generation(self, prompt: str, code: str, target_file: str, workspace: Path) -> str:
        return code

    def on_verification(self, passed: bool, errors: List[str], workspace: Path) -> Tuple[bool, List[str]]:
        return passed, errors

    def on_pipeline_complete(self, state: Dict[str, Any], workspace: Path) -> Dict[str, Any]:
        return {f"skill_{self.name}_executed": True}


class SkillLoader:
    """Discovers, parses, and loads skills and plugins from workspace and system directories."""

    def __init__(self, workspace_path: Optional[str] = None) -> None:
        self.workspace = Path(workspace_path or ".")
        self.discovered_skills: List[CustomMarkdownSkill] = []

    def parse_skill_markdown(self, file_path: Path) -> Optional[CustomMarkdownSkill]:
        """Parse a SKILL.md file with YAML frontmatter."""
        try:
            content = file_path.read_text(encoding="utf-8")
            # Parse YAML frontmatter between --- and ---
            frontmatter_match = re.search(r"^---\s*\n(.*?)\n---\s*\n(.*)$", content, re.DOTALL)
            metadata: Dict[str, Any] = {}
            instructions = content

            if frontmatter_match:
                raw_yaml = frontmatter_match.group(1)
                instructions = frontmatter_match.group(2).strip()
                for line in raw_yaml.splitlines():
                    if ":" in line:
                        k, v = line.split(":", 1)
                        metadata[k.strip()] = v.strip().strip("\"'")

            name = metadata.get("name", file_path.parent.name)
            desc = metadata.get("description", f"Custom skill loaded from {file_path.name}")

            return CustomMarkdownSkill(
                name=name,
                description=desc,
                instructions=instructions,
                metadata=metadata,
                file_path=file_path,
            )
        except Exception:
            return None

    def discover_and_register_all(self) -> List[Dict[str, Any]]:
        """Search all candidate folders and register discovered skills into SkillRegistry."""
        registry = SkillRegistry.get_instance()
        loaded = []

        candidate_dirs = [
            self.workspace / ".agents" / "skills",
            self.workspace / "skills",
            Path.home() / ".cagent" / "skills",
        ]

        for base_dir in candidate_dirs:
            if base_dir.exists() and base_dir.is_dir():
                for skill_md in base_dir.glob("**/SKILL.md"):
                    skill_obj = self.parse_skill_markdown(skill_md)
                    if skill_obj:
                        registry.register(skill_obj)
                        self.discovered_skills.append(skill_obj)
                        loaded.append(skill_obj.get_info())

        return loaded
