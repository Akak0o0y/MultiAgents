"""Unit tests for Nous Hermes Cognitive Scratchpad and XML tag protocol."""

import pytest
from cagent.graph.hermes_protocol import HermesProtocolParser


def test_hermes_scratchpad_parsing():
    """Verify Hermes tag parser extracts thought, reflection, plan, and tool calls."""
    sample_llm_response = (
        "<thought>\nI need to synthesize the contract before writing implementation.\n</thought>\n"
        "<plan>\n1. Extract types\n2. Run zero-token verification\n</plan>\n"
        "<reflection>\nPrevious attempt missed an export statement. Must use ECC.\n</reflection>\n"
        "<tool_call>\n{\"name\": \"run_command\", \"arguments\": {\"command\": \"pytest\"}}\n</tool_call>\n"
        "Here is the final verified code snippet."
    )

    parsed = HermesProtocolParser.parse_response(sample_llm_response)

    assert parsed.thought == "I need to synthesize the contract before writing implementation."
    assert "1. Extract types" in (parsed.plan or "")
    assert "Previous attempt missed" in (parsed.reflection or "")
    assert len(parsed.tool_calls) == 1
    assert parsed.tool_calls[0].name == "run_command"
    assert parsed.tool_calls[0].arguments == {"command": "pytest"}
    assert "Here is the final verified code snippet." in parsed.cleaned_response
    assert "<thought>" not in parsed.cleaned_response


def test_hermes_tools_formatting():
    """Verify tool formatting into <tools> XML structure."""
    tools = [
        {"name": "view_file", "description": "View file content", "parameters": {"path": "string"}},
    ]
    formatted = HermesProtocolParser.format_tools_system_prompt(tools)
    assert "<tools>" in formatted
    assert "view_file" in formatted
    assert "</tools>" in formatted
