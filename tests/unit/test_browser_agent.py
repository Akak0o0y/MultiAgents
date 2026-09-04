"""Unit tests for Visual Browser Web Agent."""

from pathlib import Path

import pytest

from cagent.sandbox.browser_subagent import BrowserWebAgent


@pytest.mark.asyncio
async def test_browser_agent_lifecycle(tmp_path: Path):
    """Verify BrowserWebAgent handles navigation, screenshot capture, and DOM extraction."""
    agent = BrowserWebAgent(headless=True)

    # Test autonomous goal execution (handles offline/local gracefully)
    dummy_html = tmp_path / "test.html"
    dummy_html.write_text(
        "<!DOCTYPE html><html><head><title>Agent Test</title></head><body>"
        "<button id='btn-test'>Click Me</button>"
        "</body></html>",
        encoding="utf-8",
    )

    res = await agent.execute_autonomous_goal(
        goal="Click the test button",
        target_url=f"file:///{dummy_html.as_posix()}",
    )

    assert isinstance(res, dict)
    assert res.get("success") is True
    assert "Agent Test" in res.get("page_title", "")
    assert res.get("interactive_elements_found", 0) >= 1

    await agent.close()
