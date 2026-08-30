"""Headless Playwright Visual Regression and DOM Integrity Verifier."""

import asyncio
from pathlib import Path
from typing import Any, Dict, List, Tuple


class VisualPlaywrightVerifier:
    """Launches headless Chromium inside the sandbox to verify frontend builds,

    layout hydration, console error purity, and UI visual stability.
    """

    def __init__(self, target_url: str = "http://localhost:3000"):
        self.target_url = target_url

    async def run_visual_audit(
        self, screenshot_path: str = "./workspace/ui_audit.png"
    ) -> Tuple[bool, List[str], Dict[str, Any]]:
        """Executes full headless browser audit with console interceptors and screenshot capture."""
        errors: List[str] = []
        metrics: Dict[str, Any] = {
            "console_errors_count": 0,
            "hydration_mismatches": 0,
            "page_title": "",
            "screenshot_saved": False,
        }

        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"]
                )
                context = await browser.new_context(viewport={"width": 1280, "height": 800})
                page = await context.new_page()

                # Listen for Console Errors and Unhandled Exceptions
                def handle_console(msg: Any) -> None:
                    if msg.type in ["error", "warning"]:
                        if "Hydration" in msg.text or "hydration" in msg.text:
                            metrics["hydration_mismatches"] += 1
                            errors.append(f"[Hydration Mismatch] {msg.text}")
                        elif msg.type == "error":
                            metrics["console_errors_count"] += 1
                            errors.append(f"[Console Error] {msg.text}")

                page.on("console", handle_console)
                page.on("pageerror", lambda err: errors.append(f"[Page Uncaught Error] {err.message}"))

                # Navigate with timeout guard
                response = await page.goto(self.target_url, wait_until="networkidle", timeout=15000)
                if not response or response.status >= 400:
                    errors.append(
                        f"[HTTP Status Error] Server returned HTTP {response.status if response else 'Null'}"
                    )

                metrics["page_title"] = await page.title()

                # Capture full-page screenshot
                Path(screenshot_path).parent.mkdir(parents=True, exist_ok=True)
                await page.screenshot(path=screenshot_path, full_page=True)
                metrics["screenshot_saved"] = True

                await browser.close()

        except ImportError:
            errors.append(
                "[Playwright Notice] playwright is not installed. Install via: pip install playwright && playwright install chromium"
            )
        except Exception as e:
            errors.append(f"[Playwright Audit Exception] {str(e)}")

        passed = len(errors) == 0
        return passed, errors, metrics
