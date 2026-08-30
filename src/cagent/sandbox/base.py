"""Base interfaces and protocols for isolated sandbox runners."""

from abc import ABC, abstractmethod
from typing import Optional
from pydantic import BaseModel, Field


class ExecutionResult(BaseModel):
    """Result of a command executed inside an isolated sandbox."""

    exit_code: int = Field(default=0, description="Process exit code")
    stdout: str = Field(default="", description="Standard output captured from container/VM")
    stderr: str = Field(default="", description="Standard error captured from container/VM")
    duration_ms: float = Field(default=0.0, description="Execution duration in milliseconds")


class AbstractSandboxRunner(ABC):
    """Abstract interface defining required capabilities for sandbox runners."""

    @abstractmethod
    async def initialize(self) -> None:
        """Provision sandbox container or remote code interpreter environment."""
        pass

    @abstractmethod
    async def write_file(self, relative_path: str, content: str) -> None:
        """Write file content inside the sandbox environment."""
        pass

    @abstractmethod
    async def read_file(self, relative_path: str) -> str:
        """Read file content from within the sandbox."""
        pass

    @abstractmethod
    async def exec_cmd(
        self, command: str, timeout_seconds: int = 60, env: Optional[dict] = None
    ) -> ExecutionResult:
        """Execute a shell command inside the sandbox."""
        pass

    @abstractmethod
    async def apply_patch(self, patch_content: str) -> bool:
        """Apply unified git patch inside sandbox."""
        pass

    @abstractmethod
    async def cleanup(self) -> None:
        """Safely terminate and dispose container resources."""
        pass


SandboxEnvironment = AbstractSandboxRunner
