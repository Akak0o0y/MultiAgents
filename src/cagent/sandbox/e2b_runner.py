"""Cloud-based E2B Code Interpreter sandbox driver."""

import os
import time
from typing import Optional

from cagent.sandbox.base import AbstractSandboxRunner, ExecutionResult


class E2BSandboxManager(AbstractSandboxRunner):
    """Cloud-based E2B isolated sandbox runner using the E2B Code Interpreter SDK."""

    def __init__(self, api_key: Optional[str] = None, template: str = "base"):
        self.api_key = api_key or os.getenv("E2B_API_KEY")
        self.template = template
        self.sandbox = None

    async def initialize(self) -> None:
        """Instantiate remote E2B sandbox instance."""
        if not self.api_key:
            raise ValueError("E2B_API_KEY is required to initialize E2BSandboxManager.")

        try:
            from e2b_code_interpreter import AsyncSandbox
            self.sandbox = await AsyncSandbox.create(
                template=self.template,
                api_key=self.api_key,
            )
        except Exception as e:
            raise RuntimeError(f"Failed to initialize E2B cloud sandbox: {str(e)}")

    async def write_file(self, relative_path: str, content: str) -> None:
        """Write file content inside the E2B remote container."""
        if not self.sandbox:
            raise RuntimeError("E2B sandbox is not initialized.")
        await self.sandbox.files.write(relative_path, content)

    async def read_file(self, relative_path: str) -> str:
        """Read file content from the E2B remote container."""
        if not self.sandbox:
            raise RuntimeError("E2B sandbox is not initialized.")
        return await self.sandbox.files.read(relative_path)

    async def exec_cmd(
        self, command: str, timeout_seconds: int = 60, env: Optional[dict] = None
    ) -> ExecutionResult:
        """Execute command in remote E2B container."""
        if not self.sandbox:
            raise RuntimeError("E2B sandbox is not initialized.")

        start_time = time.time()
        try:
            proc = await self.sandbox.commands.run(
                command,
                timeout=timeout_seconds,
                envs=env or {},
            )
            duration_ms = (time.time() - start_time) * 1000
            return ExecutionResult(
                exit_code=proc.exit_code or 0,
                stdout=proc.stdout or "",
                stderr=proc.stderr or "",
                duration_ms=duration_ms,
            )
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            return ExecutionResult(
                exit_code=1,
                stdout="",
                stderr=f"E2B execution failure: {str(e)}",
                duration_ms=duration_ms,
            )

    async def apply_patch(self, patch_content: str) -> bool:
        """Apply unified git patch in remote E2B sandbox."""
        await self.write_file("_agent_patch.diff", patch_content)
        res = await self.exec_cmd("git apply _agent_patch.diff")
        try:
            await self.sandbox.files.remove("_agent_patch.diff")
        except Exception:
            pass
        return res.exit_code == 0

    async def cleanup(self) -> None:
        """Close and dispose remote E2B sandbox instance."""
        if self.sandbox:
            try:
                await self.sandbox.close()
            except Exception:
                pass
            finally:
                self.sandbox = None
