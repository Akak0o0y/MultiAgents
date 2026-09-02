"""Skill Registry and Lifecycle Dispatcher for MultiAgents."""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from cagent.skills.base import BaseSkill
from cagent.skills.claude_mem import ClaudeMemSkill
from cagent.skills.ecc import ECCSkill


class SkillRegistry:
    """Central registry managing pluggable add-on skills."""

    _instance: Optional["SkillRegistry"] = None

    def __init__(self) -> None:
        self._skills: Dict[str, BaseSkill] = {}
        # Register built-in default skills
        self.register(ClaudeMemSkill())
        self.register(ECCSkill())

    @classmethod
    def get_instance(cls) -> "SkillRegistry":
        """Singleton registry accessor."""
        if cls._instance is None:
            cls._instance = SkillRegistry()
        return cls._instance

    def register(self, skill: BaseSkill) -> None:
        """Register a new skill in the registry."""
        self._skills[skill.name.lower()] = skill

    def get_skill(self, name: str) -> Optional[BaseSkill]:
        """Retrieve a registered skill by name."""
        return self._skills.get(name.lower())

    def list_skills(self) -> List[Dict[str, Any]]:
        """List all registered skills and their active status."""
        return [skill.get_info() for skill in self._skills.values()]

    def enable_skill(self, name: str) -> bool:
        """Enable a skill by name."""
        skill = self.get_skill(name)
        if skill:
            skill.enabled = True
            return True
        return False

    def disable_skill(self, name: str) -> bool:
        """Disable a skill by name."""
        skill = self.get_skill(name)
        if skill:
            skill.enabled = False
            return True
        return False

    # ------------------ Lifecycle Dispatchers ------------------

    def dispatch_pipeline_start(self, prompt: str, workspace: Path) -> Dict[str, Any]:
        """Dispatch on_pipeline_start to all active skills and aggregate results."""
        aggregated: Dict[str, Any] = {}
        for skill in self._skills.values():
            if skill.enabled:
                res = skill.on_pipeline_start(prompt, workspace)
                if isinstance(res, dict):
                    aggregated.update(res)
        return aggregated

    def dispatch_contract_synthesis(self, prompt: str, contract_content: str, workspace: Path) -> str:
        """Pass synthesized contract through all active skills."""
        current = contract_content
        for skill in self._skills.values():
            if skill.enabled:
                current = skill.on_contract_synthesis(prompt, current, workspace)
        return current

    def dispatch_code_generation(self, prompt: str, code: str, target_file: str, workspace: Path) -> str:
        """Pass generated code through active skills (e.g. ECC error correction)."""
        current = code
        for skill in self._skills.values():
            if skill.enabled:
                current = skill.on_code_generation(prompt, current, target_file, workspace)
        return current

    def dispatch_verification(self, passed: bool, errors: List[str], workspace: Path) -> Tuple[bool, List[str]]:
        """Dispatch verification events to active skills."""
        cur_passed, cur_errors = passed, errors
        for skill in self._skills.values():
            if skill.enabled:
                cur_passed, cur_errors = skill.on_verification(cur_passed, cur_errors, workspace)
        return cur_passed, cur_errors

    def dispatch_pipeline_complete(self, state: Dict[str, Any], workspace: Path) -> Dict[str, Any]:
        """Dispatch completion events (e.g. episodic memory persistence)."""
        aggregated: Dict[str, Any] = {}
        for skill in self._skills.values():
            if skill.enabled:
                res = skill.on_pipeline_complete(state, workspace)
                if isinstance(res, dict):
                    aggregated.update(res)
        return aggregated
