"""Lifecycle context managers for sandbox execution."""

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

from cagent.sandbox.base import AbstractSandboxRunner
from cagent.sandbox.docker_runner import DockerSandboxManager
from cagent.sandbox.e2b_runner import E2BSandboxManager


@asynccontextmanager
async def get_execution_sandbox(
    workspace_path: str = "./workspace",
    backend: Optional[str] = None,
    image_name: str = "node:20-slim",
) -> AsyncGenerator[AbstractSandboxRunner, None]:
    """Safe asynchronous context manager for sandbox instantiation and teardown.

    Parameters
    ----------
    workspace_path : str
        Directory to mount/use as the execution root.
    backend : Optional[str]
        Explicit backend selector ('docker', 'e2b', 'local', or 'auto').
    image_name : str
        Docker container image tag if using Docker.
    """
    selected_backend = backend or os.getenv("CAGENT_SANDBOX_BACKEND", "auto").lower()

    runner: AbstractSandboxRunner

    if selected_backend == "e2b" or (selected_backend == "auto" and os.getenv("E2B_API_KEY")):
        try:
            runner = E2BSandboxManager()
            await runner.initialize()
        except Exception:
            # Fall back to Docker / Subprocess
            runner = DockerSandboxManager(workspace_path=workspace_path, image_name=image_name)
            await runner.initialize()
    elif selected_backend in ["docker", "local", "auto"]:
        runner = DockerSandboxManager(workspace_path=workspace_path, image_name=image_name)
        await runner.initialize()
    else:
        runner = DockerSandboxManager(workspace_path=workspace_path, image_name=image_name)
        await runner.initialize()

    try:
        yield runner
    finally:
        await runner.cleanup()
