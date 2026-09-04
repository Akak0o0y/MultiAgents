"""OpenHands / OpenClaw EventStream Architecture: Action-Observation Bus."""

import time
import uuid
from collections.abc import Callable
from typing import Any, Optional

from pydantic import BaseModel, Field


class BaseEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: f"evt_{uuid.uuid4().hex[:8]}")
    event_type: str
    source: str = "agent"  # agent, environment, user, system
    timestamp: float = Field(default_factory=time.time)
    payload: dict[str, Any] = Field(default_factory=dict)


# ------------------ Actions ------------------

class CmdRunAction(BaseEvent):
    event_type: str = "action_cmd_run"
    command: str

    def __init__(self, command: str, **data: Any):
        super().__init__(command=command, payload={"command": command}, **data)


class FileEditAction(BaseEvent):
    event_type: str = "action_file_edit"
    path: str
    content: str

    def __init__(self, path: str, content: str, **data: Any):
        super().__init__(path=path, content=content, payload={"path": path, "content": content}, **data)


class BrowseURLAction(BaseEvent):
    event_type: str = "action_browse_url"
    url: str
    goal: str

    def __init__(self, url: str, goal: str, **data: Any):
        super().__init__(url=url, goal=goal, payload={"url": url, "goal": goal}, **data)


class SubagentSpawnAction(BaseEvent):
    event_type: str = "action_subagent_spawn"
    subagent_type: str
    goal: str

    def __init__(self, subagent_type: str, goal: str, **data: Any):
        super().__init__(subagent_type=subagent_type, goal=goal, payload={"subagent_type": subagent_type, "goal": goal}, **data)


class FinishAction(BaseEvent):
    event_type: str = "action_finish"
    summary: str

    def __init__(self, summary: str, **data: Any):
        super().__init__(summary=summary, payload={"summary": summary}, **data)


# ------------------ Observations ------------------

class CmdOutputObservation(BaseEvent):
    event_type: str = "observation_cmd_output"
    source: str = "environment"
    stdout: str
    stderr: str = ""
    exit_code: int = 0

    def __init__(self, stdout: str, stderr: str = "", exit_code: int = 0, **data: Any):
        super().__init__(stdout=stdout, stderr=stderr, exit_code=exit_code, payload={"stdout": stdout, "stderr": stderr, "exit_code": exit_code}, **data)


class FileObservation(BaseEvent):
    event_type: str = "observation_file"
    source: str = "environment"
    path: str
    content: str

    def __init__(self, path: str, content: str, **data: Any):
        super().__init__(path=path, content=content, payload={"path": path, "content": content}, **data)


class BrowserObservation(BaseEvent):
    event_type: str = "observation_browser"
    source: str = "environment"
    title: str
    screenshot_path: str = ""
    elements_count: int = 0

    def __init__(self, title: str, screenshot_path: str = "", elements_count: int = 0, **data: Any):
        super().__init__(title=title, screenshot_path=screenshot_path, elements_count=elements_count, payload={"title": title, "screenshot_path": screenshot_path, "elements_count": elements_count}, **data)


class ErrorObservation(BaseEvent):
    event_type: str = "observation_error"
    source: str = "environment"
    error_message: str

    def __init__(self, error_message: str, **data: Any):
        super().__init__(error_message=error_message, payload={"error": error_message}, **data)


# ------------------ EventStream Bus ------------------

class EventStreamBus:
    """Central singleton event bus for recording chronological agent trajectories."""

    _instance: Optional["EventStreamBus"] = None

    def __init__(self) -> None:
        self.events: list[BaseEvent] = []
        self._subscribers: list[Callable[[BaseEvent], None]] = []

    @classmethod
    def get_instance(cls) -> "EventStreamBus":
        """Singleton accessor."""
        if cls._instance is None:
            cls._instance = EventStreamBus()
        return cls._instance

    def publish(self, event: BaseEvent) -> None:
        """Append an event to stream and notify all listeners."""
        self.events.append(event)
        for sub in self._subscribers:
            try:
                sub(event)
            except Exception:
                pass

    def subscribe(self, callback: Callable[[BaseEvent], None]) -> None:
        """Register an observer callback."""
        self._subscribers.append(callback)

    def get_history(self, filter_type: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        """Retrieve recent events."""
        evts = self.events
        if filter_type:
            evts = [e for e in evts if e.event_type == filter_type or e.event_type.startswith(filter_type)]
        return [e.model_dump() for e in evts[-limit:]]

    def clear(self) -> None:
        """Clear the event log."""
        self.events.clear()
