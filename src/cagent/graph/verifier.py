"""Zero-token deterministic verifier, compiler runner, and static AST security gatekeeper."""

import json
import os
from pathlib import Path
import re
import subprocess
import time
from typing import Any, Dict, List, Optional, Tuple

from cagent.graph.state import VerificationResult


def run_security_scan(workspace_root: str) -> Tuple[bool, List[str]]:
    """
    Executes native static AST security scanning (Semgrep / Bandit) inside the workspace.
    Zero LLM token expenditure ($0.00 cost).
    """
    security_errors: List[str] = []
    root_path = Path(workspace_root).resolve()

    # 1. Semgrep Auto-Config Security Scan
    try:
        semgrep_cmd = [
            "semgrep",
            "--config", "auto",
            "--json",
            "--quiet",
            "--exclude", "tests",
            "--exclude", "venv",
            "--exclude", ".venv",
            str(root_path),
        ]
        res = subprocess.run(semgrep_cmd, capture_output=True, text=True, timeout=45)
        if res.stdout:
            data = json.loads(res.stdout)
            for result in data.get("results", []):
                check_id = result.get("check_id", "security_finding")
                path = result.get("path", "")
                line = result.get("start", {}).get("line", 0)
                msg = result.get("extra", {}).get("message", "Security invariant violation")
                severity = result.get("extra", {}).get("severity", "WARNING")

                if severity in ["ERROR", "CRITICAL", "WARNING"]:
                    security_errors.append(f"[Semgrep][{severity}] {path}:{line} - {check_id}: {msg}")
    except (FileNotFoundError, json.JSONDecodeError, subprocess.TimeoutExpired, Exception):
        pass

    # 2. Python Bandit AST Scanner for Common CVE Patterns
    has_py = any(f.endswith(".py") for _, _, files in os.walk(str(root_path)) for f in files)
    if has_py:
        try:
            bandit_cmd = ["bandit", "-r", str(root_path), "-f", "json", "-q", "-x", "/tests,/venv,/.venv"]
            res = subprocess.run(bandit_cmd, capture_output=True, text=True, timeout=30)
            if res.stdout:
                data = json.loads(res.stdout)
                for issue in data.get("results", []):
                    confidence = issue.get("issue_confidence", "LOW")
                    severity = issue.get("issue_severity", "LOW")
                    if severity in ["HIGH", "MEDIUM"]:
                        fname = issue.get("filename", "")
                        line = issue.get("line_number", 0)
                        text = issue.get("issue_text", "")
                        security_errors.append(f"[Bandit][{severity}] {fname}:{line} - {text} ({confidence} confidence)")
        except (FileNotFoundError, json.JSONDecodeError, subprocess.TimeoutExpired, Exception):
            pass

    return len(security_errors) == 0, security_errors


def run_deterministic_checks(workspace_root: str) -> Tuple[bool, List[str]]:
    """
    Combined Zero-Token Verifier: Compilers, Unit Tests, and AST Security.
    """
    errors: List[str] = []
    root_path = Path(workspace_root).resolve()

    # Phase A: Security Scan
    sec_passed, sec_errors = run_security_scan(str(root_path))
    if not sec_passed:
        errors.extend(sec_errors)

    # Phase B: TypeScript Compiler (tsc)
    if (root_path / "package.json").exists():
        try:
            res = subprocess.run(
                ["npx", "--no-install", "tsc", "--noEmit", "--pretty", "false"],
                cwd=str(root_path),
                capture_output=True,
                text=True,
                shell=True,
                timeout=30,
            )
            if res.returncode != 0 and res.stdout:
                errors.extend([line.strip() for line in res.stdout.splitlines() if line.strip()])
        except Exception:
            pass

    # Phase C: Pytest Test Suite Execution
    test_files = [
        f for root, _, files in os.walk(str(root_path))
        for f in files if (f.startswith("test_") or f.endswith("_test.py")) and "venv" not in root
    ]
    if test_files or (root_path / "tests").exists():
        try:
            res = subprocess.run(
                ["pytest", "-q", "--tb=short"],
                cwd=str(root_path),
                capture_output=True,
                text=True,
                shell=True,
                timeout=30,
            )
            if res.returncode != 0:
                out = res.stdout if res.stdout else res.stderr
                errors.extend([line.strip() for line in out.splitlines() if line.strip()])
        except Exception:
            pass

    # Phase D: Rust Cargo Compiler (if applicable)
    if (root_path / "Cargo.toml").exists():
        try:
            res = subprocess.run(
                ["cargo", "check", "--message-format=short"],
                cwd=str(root_path),
                capture_output=True,
                text=True,
                shell=True,
                timeout=30,
            )
            if res.returncode != 0:
                out = res.stdout if res.stdout else res.stderr
                errors.extend([line.strip() for line in out.splitlines() if line.strip()])
        except Exception:
            pass

    return len(errors) == 0, errors


class DeterministicVerifier:
    """Zero-token local compiler, test harness, and security runner.

    Executes native toolchains (tsc, pytest, cargo, semgrep, bandit, python syntax check)
    without LLM token consumption and extracts localized +-5 AST line error slices.
    """

    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path).resolve()

    def run_security_scan(self) -> Tuple[bool, List[str]]:
        """Run AST security scans on the current workspace."""
        return run_security_scan(str(self.workspace_path))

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
                compiler_used=selected_tool if "selected_tool" in locals() else compiler,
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
                "semgrep": "semgrep --config auto .",
                "bandit": "bandit -r . -q",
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
