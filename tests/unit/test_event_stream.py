"""Unit tests for OpenHands EventStream Action-Observation Bus."""

import pytest
from cagent.graph.event_stream import (
    BrowseURLAction,
    CmdOutputObservation,
    CmdRunAction,
    ErrorObservation,
    EventStreamBus,
    FileEditAction,
    FileObservation,
    FinishAction,
)


def test_event_stream_lifecycle():
    """Verify EventStreamBus captures chronological actions and observations."""
    bus = EventStreamBus.get_instance()
    bus.clear()

    # Track observer notifications
    received = []
    bus.subscribe(lambda evt: received.append(evt.event_type))

    # Publish actions and observations
    bus.publish(CmdRunAction(command="pytest tests/"))
    bus.publish(CmdOutputObservation(stdout="12 passed", exit_code=0))
    bus.publish(FileEditAction(path="src/app.py", content="print('hello')"))
    bus.publish(FileObservation(path="src/app.py", content="print('hello')"))
    bus.publish(BrowseURLAction(url="http://localhost:3000", goal="Verify page"))
    bus.publish(FinishAction(summary="Task completed successfully"))

    assert len(received) == 6
    assert received[0] == "action_cmd_run"
    assert received[1] == "observation_cmd_output"

    history = bus.get_history()
    assert len(history) == 6

    # Test filtering
    cmd_history = bus.get_history(filter_type="action_cmd_run")
    assert len(cmd_history) == 1
    assert cmd_history[0]["payload"]["command"] == "pytest tests/"
