"""Nous Hermes Cognitive Scratchpad and XML Function Calling Protocol Parser."""

import json
import re
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class HermesToolCall(BaseModel):
    name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)


class HermesThoughtStream(BaseModel):
    raw_content: str
    thought: Optional[str] = None
    reflection: Optional[str] = None
    plan: Optional[str] = None
    tool_calls: List[HermesToolCall] = Field(default_factory=list)
    cleaned_response: str = ""


class HermesProtocolParser:
    """Parses and formats structured XML/JSON Hermes tags for frontier reasoning models."""

    @staticmethod
    def parse_response(text: str) -> HermesThoughtStream:
        """Extracts <thought>, <reflection>, <plan>, and <tool_call> tags from model outputs."""
        thought_match = re.search(r"<thought>(.*?)</thought>", text, re.DOTALL | re.IGNORECASE)
        reflection_match = re.search(r"<reflection>(.*?)</reflection>", text, re.DOTALL | re.IGNORECASE)
        plan_match = re.search(r"<plan>(.*?)</plan>", text, re.DOTALL | re.IGNORECASE)

        thought = thought_match.group(1).strip() if thought_match else None
        reflection = reflection_match.group(1).strip() if reflection_match else None
        plan = plan_match.group(1).strip() if plan_match else None

        tool_calls: List[HermesToolCall] = []
        for match in re.finditer(r"<tool_call>(.*?)</tool_call>", text, re.DOTALL | re.IGNORECASE):
            raw_call = match.group(1).strip()
            try:
                data = json.loads(raw_call)
                if isinstance(data, dict) and "name" in data:
                    tool_calls.append(
                        HermesToolCall(
                            name=data["name"],
                            arguments=data.get("arguments", data.get("parameters", {})),
                        )
                    )
            except Exception:
                pass

        # Clean output of scratchpad tags for human consumption
        cleaned = re.sub(r"<thought>.*?</thought>", "", text, flags=re.DOTALL | re.IGNORECASE)
        cleaned = re.sub(r"<reflection>.*?</reflection>", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
        cleaned = re.sub(r"<plan>.*?</plan>", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
        cleaned = re.sub(r"<tool_call>.*?</tool_call>", "", cleaned, flags=re.DOTALL | re.IGNORECASE).strip()

        return HermesThoughtStream(
            raw_content=text,
            thought=thought,
            reflection=reflection,
            plan=plan,
            tool_calls=tool_calls,
            cleaned_response=cleaned,
        )

    @staticmethod
    def format_tools_system_prompt(tools: List[Dict[str, Any]]) -> str:
        """Formats tools into the standard Hermes <tools> XML block."""
        tools_str = json.dumps(tools, indent=2)
        return (
            "<tools>\n"
            f"{tools_str}\n"
            "</tools>\n\n"
            "You may use special XML tags for cognitive depth:\n"
            "- <thought>Your internal reasoning</thought>\n"
            "- <plan>Your step-by-step roadmap</plan>\n"
            "- <reflection>Critique of current state or previous errors</reflection>\n"
            "- <tool_call>{\"name\": \"tool_name\", \"arguments\": {}}</tool_call>\n"
        )

    @staticmethod
    def format_tool_response(name: str, result: Any) -> str:
        """Formats the execution result into the <tool_response> XML tag."""
        res_str = json.dumps(result) if not isinstance(result, str) else result
        return f"<tool_response>\n{{\"name\": \"{name}\", \"content\": {res_str}}}\n</tool_response>"
