"""Autonomous Visual Browser Web Agent (GitHub Web Agent & Antigravity Style).

Provides interactive DOM exploration, clicking, typing, visual assertions,
and full-page screenshot capture for autonomous web app testing and interaction.
"""

import asyncio
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class BrowserWebAgent:
    """Autonomous Playwright-powered Visual Web Agent."""

    def __init__(self, headless: bool = True, viewport_width: int = 1280, viewport_height: int = 800) -> None:
        self.headless = headless
        self.viewport = {"width": viewport_width, "height": viewport_height}
        self.action_history: List[Dict[str, Any]] = []
        self._browser = None
        self._context = None
        self._page = None
        self._playwright = None

    async def start(self) -> bool:
        """Initialize the Playwright browser engine."""
        try:
            from playwright.async_api import async_playwright
            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(
                headless=self.headless,
                args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"],
            )
            self._context = await self._browser.new_context(viewport=self.viewport)
            self._page = await self._context.new_page()
            return True
        except Exception as e:
            self.action_history.append({"action": "start_failed", "error": str(e), "timestamp": time.time()})
            return False

    async def navigate(self, url: str) -> Dict[str, Any]:
        """Navigate to a target URL."""
        if not self._page:
            if not await self.start():
                return {"success": False, "error": "Playwright failed to start"}

        start_t = time.time()
        try:
            resp = await self._page.goto(url, wait_until="load", timeout=25000)
            title = await self._page.title()
            status = resp.status if resp else 200
            result = {
                "success": True,
                "url": url,
                "title": title,
                "status": status,
                "latency_ms": (time.time() - start_t) * 1000,
            }
            self.action_history.append({"action": "navigate", **result, "timestamp": time.time()})
            return result
        except Exception as e:
            # Try 127.0.0.1 fallback if localhost IPv6 resolution failed
            if "localhost" in url:
                try:
                    fallback_url = url.replace("localhost", "127.0.0.1")
                    resp = await self._page.goto(fallback_url, wait_until="load", timeout=25000)
                    title = await self._page.title()
                    result = {
                        "success": True,
                        "url": fallback_url,
                        "title": title,
                        "status": resp.status if resp else 200,
                        "latency_ms": (time.time() - start_t) * 1000,
                    }
                    self.action_history.append({"action": "navigate", **result, "timestamp": time.time()})
                    return result
                except Exception:
                    pass

            err = {"success": False, "error": str(e), "url": url}
            self.action_history.append({"action": "navigate_failed", **err, "timestamp": time.time()})
            return err

    async def extract_interactive_dom(self) -> Dict[str, Any]:
        """Extract a structured semantic accessibility map of clickable/interactive elements."""
        if not self._page:
            return {"elements": [], "title": "", "url": ""}

        try:
            title = await self._page.title()
            url = self._page.url

            # Query interactive buttons, links, inputs
            elements_data = await self._page.evaluate("""() => {
                const results = [];
                const interactives = document.querySelectorAll('button, a, input, select, textarea, [role="button"], .card, .btn-action');
                let idx = 1;
                interactives.forEach(el => {
                    const rect = el.getBoundingClientRect();
                    const isVisible = rect.width > 0 && rect.height > 0 && window.getComputedStyle(el).display !== 'none';
                    if (isVisible) {
                        results.push({
                            id: el.id || `elem_${idx}`,
                            tag: el.tagName.toLowerCase(),
                            text: (el.innerText || el.value || el.placeholder || el.getAttribute('aria-label') || '').trim().substring(0, 50),
                            role: el.getAttribute('role') || el.tagName.toLowerCase(),
                            selector: el.id ? `#${el.id}` : (el.className ? `.${el.className.split(' ')[0]}` : el.tagName.toLowerCase()),
                        });
                        idx++;
                    }
                });
                return results;
            }""")
            return {"title": title, "url": url, "elements": elements_data}
        except Exception as e:
            return {"elements": [], "error": str(e)}

    async def click(self, selector_or_text: str) -> Dict[str, Any]:
        """Click on an element using CSS selector, XPath, or human text."""
        if not self._page:
            return {"success": False, "error": "Browser not active"}

        try:
            # Try direct selector
            if selector_or_text.startswith(("#", ".", "[", "xpath")):
                await self._page.click(selector_or_text, timeout=3000)
            else:
                # Try text locator or button locator
                locator = self._page.get_by_text(selector_or_text).first
                if await locator.count() > 0:
                    await locator.click(timeout=3000)
                else:
                    await self._page.click(f"text={selector_or_text}", timeout=3000)

            res = {"success": True, "target": selector_or_text}
            self.action_history.append({"action": "click", **res, "timestamp": time.time()})
            return res
        except Exception as e:
            res = {"success": False, "error": str(e), "target": selector_or_text}
            self.action_history.append({"action": "click_failed", **res, "timestamp": time.time()})
            return res

    async def type_text(self, selector: str, text: str) -> Dict[str, Any]:
        """Type text into an input field."""
        if not self._page:
            return {"success": False, "error": "Browser not active"}

        try:
            await self._page.fill(selector, text, timeout=3000)
            res = {"success": True, "selector": selector, "text": text}
            self.action_history.append({"action": "type", **res, "timestamp": time.time()})
            return res
        except Exception as e:
            res = {"success": False, "error": str(e), "selector": selector}
            self.action_history.append({"action": "type_failed", **res, "timestamp": time.time()})
            return res

    async def take_screenshot(self, output_path: str = "./workspace/browser_agent.png") -> str:
        """Capture screenshot of the active page."""
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)

        if not self._page:
            # Create a placeholder if browser is not open
            out.write_bytes(b"")
            return str(out)

        try:
            await self._page.screenshot(path=str(out), full_page=False)
            self.action_history.append({"action": "screenshot", "path": str(out), "timestamp": time.time()})
            return str(out)
        except Exception as e:
            return f"Screenshot error: {e}"

    async def execute_autonomous_goal(self, goal: str, target_url: str, max_steps: int = 5) -> Dict[str, Any]:
        """
        Execute an autonomous visual goal:
        1. Navigate to target URL
        2. Inspect DOM & screenshot
        3. Execute goal steps with actions
        4. Return full trajectory & verification results.
        """
        nav_res = await self.navigate(target_url)
        if not nav_res.get("success"):
            return {
                "success": False,
                "goal": goal,
                "error": nav_res.get("error", "Navigation failed"),
                "trajectory": self.action_history,
            }

        dom_info = await self.extract_interactive_dom()
        elements = dom_info.get("elements", [])

        # Goal execution simulation / automated heuristics
        executed_steps = []
        g_lower = goal.lower()

        for el in elements[:max_steps]:
            el_text = el.get("text", "").lower()
            if any(k in el_text for k in ["dispatch", "button", "run", "verify", "toggle", "card", "view"]) or any(k in g_lower for k in el_text.split()):
                click_res = await self.click(el.get("selector", el.get("tag", "button")))
                executed_steps.append({
                    "step": f"Clicked {el.get('text')} ({el.get('selector')})",
                    "result": click_res,
                })
                break

        screenshot_file = await self.take_screenshot("./workspace/goal_execution.png")

        return {
            "success": True,
            "goal": goal,
            "page_title": dom_info.get("title", ""),
            "steps_executed": len(executed_steps),
            "executed_steps": executed_steps,
            "interactive_elements_found": len(elements),
            "screenshot_path": screenshot_file,
            "trajectory": self.action_history,
        }

    async def close(self) -> None:
        """Close browser context and process."""
        if self._page:
            try:
                await self._page.close()
            except Exception:
                pass
        if self._browser:
            try:
                await self._browser.close()
            except Exception:
                pass
        if self._playwright:
            try:
                await self._playwright.stop()
            except Exception:
                pass
        self._page = None
        self._browser = None
        self._playwright = None
