"""Base skill definition and lifecycle interfaces for MultiAgents add-on skills."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class BaseSkill(ABC):
    """Abstract base class for all MultiAgents pluggable skills."""

    def __init__(self, name: str, description: str, version: str = "1.0.0") -> None:
        self.name = name
        self.description = description
        self.version = version
        self.enabled = True

    @abstractmethod
    def on_pipeline_start(self, prompt: str, workspace: Path) -> dict[str, Any]:
        """Hook called when the multi-agent pipeline begins execution."""
        pass

    @abstractmethod
    def on_contract_synthesis(self, prompt: str, contract_content: str, workspace: Path) -> str:
        """Hook to augment or validate synthesized contracts."""
        pass

    @abstractmethod
    def on_code_generation(self, prompt: str, code: str, target_file: str, workspace: Path) -> str:
        """Hook to post-process, validate, or apply error correction to generated code."""
        pass

    @abstractmethod
    def on_verification(self, passed: bool, errors: list[str], workspace: Path) -> tuple[bool, list[str]]:
        """Hook called during verification to log metrics, memory, or apply self-healing."""
        pass

    @abstractmethod
    def on_pipeline_complete(self, state: dict[str, Any], workspace: Path) -> dict[str, Any]:
        """Hook called upon successful completion of the workflow."""
        pass

    def get_info(self) -> dict[str, Any]:
        """Return metadata describing the skill."""
        return {
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "enabled": self.enabled,
        }
