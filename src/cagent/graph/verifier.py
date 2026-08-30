"""Zero-token deterministic verifier and compiler runner."""

import os
import re
import subprocess
import time
from pathlib import Path
from typing import Optional, Tuple

from cagent.graph.state import VerificationResult


class DeterministicVerifier:
    """Zero-token local compiler and test harness runner.

    Executes native toolchains (tsc, pytest, cargo, ruff, mypy, python syntax check)
    without LLM token consumption and extracts localized +-5 AST line error slices.
    """

    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path).resolve()

    def run_check(self, compiler: str = "auto", custom_cmd: Optional[str] = None) -> VerificationResult:
        """Execute deterministic compilation / test verification."""
        start_time = time.time()

        if custom_cmd:
            cmd = custom_cmd
            selected_tool = "custom"
        else:
            selected_tool, cmd = self._detect_or_select_tool(compiler)

        try:
            process = subprocess.run(
                cmd,
                shell=True,
                cwd=str(self.workspace_path),
                capture_output=True,
                text=True,
                timeout=60,
            )
            duration_ms = (time.time() - start_time) * 1000

            stdout = process.stdout or ""
            stderr = process.stderr or ""
            passed = process.returncode == 0

            target_file, error_line = self._parse_error_location(stdout + "\n" + stderr, selected_tool)
            ast_slice = None
            if not passed and target_file and error_line:
                ast_slice = self._extract_ast_error_slice(target_file, error_line, context_lines=5)

            return VerificationResult(
                passed=passed,
                exit_code=process.returncode,
                stdout=stdout,
                stderr=stderr,
                target_file=target_file,
                error_line_number=error_line,
                ast_error_slice=ast_slice,
                compiler_used=selected_tool,
                duration_ms=duration_ms,
            )

        except subprocess.TimeoutExpired:
            return VerificationResult(
                passed=False,
                exit_code=124,
                stdout="",
                stderr="Deterministic verification timed out after 60 seconds.",
                compiler_used=selected_tool if 'selected_tool' in locals() else compiler,
                duration_ms=(time.time() - start_time) * 1000,
            )
        except Exception as e:
            return VerificationResult(
                passed=False,
                exit_code=1,
                stdout="",
                stderr=f"Verifier execution failure: {str(e)}",
                compiler_used="system",
                duration_ms=(time.time() - start_time) * 1000,
            )

    def _detect_or_select_tool(self, compiler: str) -> Tuple[str, str]:
        """Detect language toolchain in the workspace or use specified compiler."""
        if compiler != "auto":
            commands = {
                "tsc": "npx --no-install tsc --noEmit",
                "pytest": "pytest -q",
                "cargo": "cargo check",
                "python": "python -m compileall -q .",
                "ruff": "ruff check .",
                "mypy": "mypy .",
            }
            return compiler, commands.get(compiler, compiler)

        # Auto-detection based on project files
        if (self.workspace_path / "tsconfig.json").exists():
            return "tsc", "npx --no-install tsc --noEmit"
        if (self.workspace_path / "Cargo.toml").exists():
            return "cargo", "cargo check"
        if (self.workspace_path / "pytest.ini").exists() or (self.workspace_path / "tests").exists():
            return "pytest", "pytest -q"
        if (self.workspace_path / "pyproject.toml").exists():
            return "python", "python -m compileall -q ."

        # Fallback to python syntax check across workspace
        return "python", "python -m compileall -q ."

    def _parse_error_location(self, output: str, compiler: str) -> Tuple[Optional[str], Optional[int]]:
        """Parse compiler error output to locate the culprit file and line number."""
        # Pattern 1: TypeScript / GCC style: file.ts(12,5): error TS2322... or file.ts:12:5
        ts_match = re.search(r"([a-zA-Z0-9_\-./\\]+\.(?:ts|tsx|js|jsx|py|rs))[:\(](\d+)[:,\)]", output)
        if ts_match:
            return ts_match.group(1), int(ts_match.group(2))

        # Pattern 2: Python traceback / Pytest: File "path/to/file.py", line 42
        py_match = re.search(r'File "([^"]+)", line (\d+)', output)
        if py_match:
            return py_match.group(1), int(py_match.group(2))

        # Pattern 3: Cargo: --> src/main.rs:14:5
        cargo_match = re.search(r"-->\s+([a-zA-Z0-9_\-./\\]+\.rs):(\d+):(\d+)", output)
        if cargo_match:
            return cargo_match.group(1), int(cargo_match.group(2))

        return None, None

    def _extract_ast_error_slice(
        self, relative_path: str, line_number: int, context_lines: int = 5
    ) -> Optional[str]:
        """Extract a localized +- context_lines window around the error line."""
        file_path = self.workspace_path / relative_path
        if not file_path.exists() or not file_path.is_file():
            # Try finding matching filename in workspace
            matches = list(self.workspace_path.rglob(Path(relative_path).name))
            if matches:
                file_path = matches[0]
            else:
                return None

        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()

            total_lines = len(lines)
            start_line = max(1, line_number - context_lines)
            end_line = min(total_lines, line_number + context_lines)

            slice_output = [
                f"--- Error Context: {relative_path} (Lines {start_line}-{end_line}, Failing Line: {line_number}) ---"
            ]

            for i in range(start_line, end_line + 1):
                idx = i - 1
                if 0 <= idx < total_lines:
                    prefix = ">>>" if i == line_number else "   "
                    slice_output.append(f"{prefix} {i:4d} | {lines[idx].rstrip()}")

            return "\n".join(slice_output)
        except Exception:
            return None
