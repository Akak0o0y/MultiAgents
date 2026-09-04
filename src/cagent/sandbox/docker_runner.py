"""Docker-based isolated sandbox runner."""

import asyncio
import os
import time
import warnings
from pathlib import Path

from cagent.sandbox.base import AbstractSandboxRunner, ExecutionResult


class DockerSandboxManager(AbstractSandboxRunner):
    """Local Docker-based sandbox execution driver.

    Spawns isolated container with resource bounds and mounted workspace.
    """

    def __init__(
        self,
        workspace_path: str = "./workspace",
        image_name: str = "node:20-slim",
        memory_limit: str = "2g",
        cpu_quota: int = 200000,
    ):
        self.workspace_path = Path(workspace_path).resolve()
        self.image_name = os.getenv("CAGENT_DOCKER_IMAGE", image_name)
        self.memory_limit = memory_limit
        self.cpu_quota = cpu_quota
        self.container_id: str | None = None
        self._docker_client = None
        # True only once a container is actually running. Every ExecutionResult
        # produced while this is False reports isolated=False.
        self.isolated = False

    async def initialize(self) -> None:
        """Initialize Docker container running in background detached mode."""
        self.workspace_path.mkdir(parents=True, exist_ok=True)
        try:
            import docker
            self._docker_client = docker.from_env()
            container = self._docker_client.containers.run(
                self.image_name,
                command="tail -f /dev/null",
                detach=True,
                volumes={str(self.workspace_path): {"bind": "/workspace", "mode": "rw"}},
                working_dir="/workspace",
                mem_limit=self.memory_limit,
                cpu_quota=self.cpu_quota,
                remove=True,
            )
            self.container_id = container.id
            self.isolated = True
        except Exception as exc:
            # Docker is unavailable. Commands will run directly on the host, which
            # is NOT isolation — so say so loudly instead of degrading silently,
            # and let an operator demand a real sandbox via CAGENT_REQUIRE_SANDBOX.
            self.container_id = None
            self.isolated = False
            if os.getenv("CAGENT_REQUIRE_SANDBOX", "").strip().lower() in {"1", "true", "yes", "on"}:
                raise RuntimeError(
                    f"Docker sandbox unavailable and CAGENT_REQUIRE_SANDBOX is set: {exc}"
                ) from exc
            warnings.warn(
                f"[cagent] Docker sandbox unavailable ({type(exc).__name__}: {exc}). "
                f"Commands will execute directly on the host WITHOUT isolation. "
                f"Set CAGENT_REQUIRE_SANDBOX=1 to fail instead.",
                RuntimeWarning,
                stacklevel=2,
            )

    async def write_file(self, relative_path: str, content: str) -> None:
        """Write file to disk / mounted container workspace."""
        dest = self.workspace_path / relative_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")

    async def read_file(self, relative_path: str) -> str:
        """Read file from mounted container workspace."""
        target = self.workspace_path / relative_path
        if not target.exists():
            raise FileNotFoundError(f"File not found in sandbox: {relative_path}")
        return target.read_text(encoding="utf-8")

    async def exec_cmd(
        self, command: str, timeout_seconds: int = 60, env: dict | None = None
    ) -> ExecutionResult:
        """Execute command inside Docker container or fallback local sandbox."""
        start_time = time.time()

        if self.container_id and self._docker_client:
            try:
                container = self._docker_client.containers.get(self.container_id)
                exit_code, output = container.exec_run(
                    cmd=["/bin/sh", "-c", command],
                    environment=env or {},
                    workdir="/workspace",
                )
                duration_ms = (time.time() - start_time) * 1000
                output_str = output.decode("utf-8", errors="replace") if isinstance(output, bytes) else str(output)
                return ExecutionResult(
                    exit_code=exit_code,
                    stdout=output_str if exit_code == 0 else "",
                    stderr=output_str if exit_code != 0 else "",
                    duration_ms=duration_ms,
                )
            except Exception as e:
                return ExecutionResult(
                    exit_code=1,
                    stdout="",
                    stderr=f"Docker exec error: {str(e)}",
                    duration_ms=(time.time() - start_time) * 1000,
                )

        # Local async subprocess fallback
        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                cwd=str(self.workspace_path),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env={**os.environ, **(env or {})},
            )
            try:
                stdout_b, stderr_b = await asyncio.wait_for(
                    proc.communicate(), timeout=float(timeout_seconds)
                )
                duration_ms = (time.time() - start_time) * 1000
                return ExecutionResult(
                    exit_code=proc.returncode or 0,
                    stdout=stdout_b.decode("utf-8", errors="replace"),
                    stderr=stderr_b.decode("utf-8", errors="replace"),
                    duration_ms=duration_ms,
                    isolated=False,
                )
            except asyncio.TimeoutError:
                proc.kill()
                return ExecutionResult(
                    exit_code=124,
                    stdout="",
                    stderr=f"Execution timed out after {timeout_seconds}s.",
                    duration_ms=(time.time() - start_time) * 1000,
                )
        except Exception as e:
            return ExecutionResult(
                exit_code=1,
                stdout="",
                stderr=f"Subprocess error: {str(e)}",
                duration_ms=(time.time() - start_time) * 1000,
            )

    async def apply_patch(self, patch_content: str) -> bool:
        """Apply unified git patch in workspace."""
        patch_file = self.workspace_path / "_agent_patch.diff"
        patch_file.write_text(patch_content, encoding="utf-8")
        res = await self.exec_cmd("git apply _agent_patch.diff")
        if patch_file.exists():
            patch_file.unlink()
        return res.exit_code == 0

    async def cleanup(self) -> None:
        """Stop and remove Docker container."""
        if self.container_id and self._docker_client:
            try:
                container = self._docker_client.containers.get(self.container_id)
                container.stop(timeout=2)
            except Exception:
                pass
            finally:
                self.container_id = None
