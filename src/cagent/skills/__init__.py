"""MultiAgents Skills & Add-Ons Subsystem."""

from cagent.skills.base import BaseSkill
from cagent.skills.claude_mem import ClaudeMemSkill
from cagent.skills.ecc import ECCSkill
from cagent.skills.registry import SkillRegistry

__all__ = ["BaseSkill", "ClaudeMemSkill", "ECCSkill", "SkillRegistry"]
