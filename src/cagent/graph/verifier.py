"""Zero-token deterministic verifier, compiler runner, and static AST security gatekeeper."""

import json
import os
import re
import shutil
import subprocess
import sys
import time
import warnings
from pathlib import Path

from cagent.graph.state import VerificationResult


def find_scanner_executable(name: str) -> str | None:
    """Locate a scanner console script.

    The running interpreter's own scripts directory is checked first so the
    scanner is found even when the virtualenv is not on PATH, which is the
    common case when cagent is invoked via an absolute interpreter path.
    """
    scripts_dir = Path(sys.executable).parent
    for candidate in (scripts_dir / name, scripts_dir / f"{name}.exe"):
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def _scan_timeout(env_var: str, default: int) -> int:
    """Read a security-scanner timeout budget from the environment."""
    try:
        return max(1, int(os.getenv(env_var, str(default))))
    except (TypeError, ValueError):
        return default


def report_scanner_incomplete(scanner: str, detail: str) -> None:
    """Surface a security scanner that did not produce results.

    A gate that never ran must not be reported as a clean pass, so every
    skipped, crashed, or timed-out scanner raises a warning instead of being
    swallowed. Findings themselves stay separate: an unavailable scanner is a
    coverage gap, not a security violation.
    """
    warnings.warn(
        f"[cagent] {scanner} security scan did not complete ({detail}). "
        f"Security findings from this run are incomplete.",
        RuntimeWarning,
        stacklevel=3,
    )


def report_check_incomplete(check: str, detail: str) -> None:
    """Surface a compiler or test phase that did not produce a verdict.

    The tsc, pytest, and cargo phases used to end in `except Exception: pass`, so a
    missing toolchain, a crash, and a timeout were all indistinguishable from a
    clean compile. As with the security scanners, a phase that never ran is a
    coverage gap and is reported as a warning — never as a finding, and never as a
    silent pass.
    """
    warnings.warn(
        f"[cagent] {check} check did not complete ({detail}). "
        f"Verification results from this run are incomplete.",
        RuntimeWarning,
        stacklevel=3,
    )


def _semgrep_enabled() -> bool:
    """Whether the semgrep pass is enabled.

    Semgrep is opt-in because its `p/default` ruleset is downloaded from the
    registry on every invocation and routinely exceeds two minutes, which is
    unusable in the per-branch verification path. Bandit runs locally in under
    a second and stays on unconditionally. When semgrep is skipped the caller
    is still warned, so a disabled scanner never reads as a clean pass.
    """
    return os.getenv("CAGENT_ENABLE_SEMGREP", "").strip().lower() in {"1", "true", "yes", "on"}


def _run_semgrep(root_path: Path, security_errors: list[str]) -> None:
    """Run semgrep over the workspace and append its findings."""
    try:
        # `python -m semgrep` is deprecated since 1.38.0 and exits without emitting
        # JSON, so prefer the console script and only fall back to the module form.
        semgrep_exe = find_scanner_executable("semgrep")
        semgrep_launcher = [semgrep_exe] if semgrep_exe else [sys.executable, "-m", "semgrep"]
        semgrep_cmd = [
            *semgrep_launcher,
            "--config", "p/default",
            "--metrics=off",
            "--disable-version-check",
            "--json",
            "--quiet",
            "--exclude", "tests",
            "--exclude", "venv",
            "--exclude", ".venv",
            str(root_path),
        ]
        res = subprocess.run(
            semgrep_cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=_scan_timeout("CAGENT_SEMGREP_TIMEOUT", 120),
        )
        if not (res.stdout or "").strip():
            # semgrep emits JSON even with zero findings, so empty stdout means
            # it never ran (most often: the optional extra is not installed).
            stderr_text = (res.stderr or "").strip()
            report_scanner_incomplete(
                "semgrep",
                stderr_text.splitlines()[-1][:200]
                if stderr_text
                else f"exit code {res.returncode}, no output",
            )
            return

        data = json.loads(res.stdout)
        for result in data.get("results", []):
            check_id = result.get("check_id", "security_finding")
            path = result.get("path", "")
            line = result.get("start", {}).get("line", 0)
            msg = result.get("extra", {}).get("message", "Security invariant violation")
            severity = result.get("extra", {}).get("severity", "WARNING")

            if severity in ["ERROR", "CRITICAL", "WARNING"]:
                security_errors.append(f"[Semgrep][{severity}] {path}:{line} - {check_id}: {msg}")
    except FileNotFoundError:
        report_scanner_incomplete("semgrep", "interpreter or executable not found")
    except subprocess.TimeoutExpired:
        report_scanner_incomplete("semgrep", "timed out; raise CAGENT_SEMGREP_TIMEOUT")
    except json.JSONDecodeError as exc:
        report_scanner_incomplete("semgrep", f"unparsable JSON output: {exc}")
    except OSError as exc:
        report_scanner_incomplete("semgrep", f"{type(exc).__name__}: {exc}")


def run_security_scan(workspace_root: str) -> tuple[bool, list[str]]:
    """
    Executes native static AST security scanning (Semgrep / Bandit) inside the workspace.
    Zero LLM token expenditure ($0.00 cost).
    """
    security_errors: list[str] = []
    root_path = Path(workspace_root).resolve()

    # 1. Semgrep Auto-Config Security Scan (opt-in)
    if _semgrep_enabled():
        _run_semgrep(root_path, security_errors)
    else:
        report_scanner_incomplete(
            "semgrep",
            "disabled by default; set CAGENT_ENABLE_SEMGREP=1 to enable it "
            "(the p/default ruleset is fetched over the network and commonly "
            "exceeds two minutes per scan)",
        )

    # 2. Python Bandit AST Scanner for Common CVE Patterns
    has_py = any(f.endswith(".py") for _, _, files in os.walk(str(root_path)) for f in files)
    if has_py:
        try:
            bandit_cmd = [sys.executable, "-m", "bandit", "-r", str(root_path), "-f", "json", "-q", "-x", "/tests,/venv,/.venv"]
            res = subprocess.run(
                bandit_cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=_scan_timeout("CAGENT_BANDIT_TIMEOUT", 30),
            )
            if not (res.stdout or "").strip():
                report_scanner_incomplete(
                    "bandit",
                    (res.stderr or "").strip().splitlines()[-1][:200]
                    if (res.stderr or "").strip()
                    else f"exit code {res.returncode}, no output",
                )
            else:
                data = json.loads(res.stdout)
                for issue in data.get("results", []):
                    confidence = issue.get("issue_confidence", "LOW")
                    severity = issue.get("issue_severity", "LOW")
                    if severity in ["HIGH", "MEDIUM"]:
                        fname = issue.get("filename", "")
                        line = issue.get("line_number", 0)
                        text = issue.get("issue_text", "")
                        security_errors.append(f"[Bandit][{severity}] {fname}:{line} - {text} ({confidence} confidence)")
        except FileNotFoundError:
            report_scanner_incomplete("bandit", "interpreter or executable not found")
        except subprocess.TimeoutExpired:
            report_scanner_incomplete("bandit", "timed out; raise CAGENT_BANDIT_TIMEOUT")
        except json.JSONDecodeError as exc:
            report_scanner_incomplete("bandit", f"unparsable JSON output: {exc}")
        except OSError as exc:
            report_scanner_incomplete("bandit", f"{type(exc).__name__}: {exc}")

    return len(security_errors) == 0, security_errors


def run_deterministic_checks(workspace_root: str) -> tuple[bool, list[str]]:
    """
    Combined Zero-Token Verifier: Compilers, Unit Tests, and AST Security.
    """
    errors: list[str] = []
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
                encoding="utf-8",
                errors="replace",
                shell=True,
                timeout=_scan_timeout("CAGENT_TSC_TIMEOUT", 30),
            )
            if res.returncode != 0 and res.stdout:
                errors.extend([line.strip() for line in res.stdout.splitlines() if line.strip()])
        except FileNotFoundError:
            report_check_incomplete("tsc", "npx not found on PATH")
        except subprocess.TimeoutExpired:
            report_check_incomplete("tsc", "timed out; raise CAGENT_TSC_TIMEOUT")
        except OSError as exc:
            report_check_incomplete("tsc", f"{type(exc).__name__}: {exc}")

    # Phase C: Pytest Test Suite Execution
    test_files = [
        f for root, _, files in os.walk(str(root_path))
        for f in files if (f.startswith("test_") or f.endswith("_test.py")) and "venv" not in root
    ]
    if test_files or (root_path / "tests").exists():
        try:
            env = os.environ.copy()
            env["PYTHONPATH"] = f"{root_path}{os.pathsep}{root_path / 'src'}{os.pathsep}{env.get('PYTHONPATH', '')}"
            res = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "--tb=short"],
                cwd=str(root_path),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=_scan_timeout("CAGENT_PYTEST_TIMEOUT", 30),
            )
            if res.returncode != 0:
                out = res.stdout if res.stdout else res.stderr
                errors.extend([line.strip() for line in out.splitlines() if line.strip()])
        except FileNotFoundError:
            report_check_incomplete("pytest", "interpreter not found")
        except subprocess.TimeoutExpired:
            report_check_incomplete("pytest", "timed out; raise CAGENT_PYTEST_TIMEOUT")
        except OSError as exc:
            report_check_incomplete("pytest", f"{type(exc).__name__}: {exc}")

    # Phase D: Rust Cargo Compiler (if applicable)
    if (root_path / "Cargo.toml").exists():
        try:
            res = subprocess.run(
                ["cargo", "check", "--message-format=short"],
                cwd=str(root_path),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=True,
                timeout=_scan_timeout("CAGENT_CARGO_TIMEOUT", 30),
            )
            if res.returncode != 0:
                out = res.stdout if res.stdout else res.stderr
                errors.extend([line.strip() for line in out.splitlines() if line.strip()])
        except FileNotFoundError:
            report_check_incomplete("cargo", "cargo not found on PATH")
        except subprocess.TimeoutExpired:
            report_check_incomplete("cargo", "timed out; raise CAGENT_CARGO_TIMEOUT")
        except OSError as exc:
            report_check_incomplete("cargo", f"{type(exc).__name__}: {exc}")

    return len(errors) == 0, errors


class DeterministicVerifier:
    """Zero-token local compiler, test harness, and security runner.

    Executes native toolchains (tsc, pytest, cargo, semgrep, bandit, python syntax check)
    without LLM token consumption and extracts localized +-5 AST line error slices.
    """

    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path).resolve()

    def run_security_scan(self) -> tuple[bool, list[str]]:
        """Run AST security scans on the current workspace."""
        return run_security_scan(str(self.workspace_path))

    def run_check(self, compiler: str = "auto", custom_cmd: str | None = None) -> VerificationResult:
        """Execute deterministic compilation / test verification."""
        start_time = time.time()

        if custom_cmd:
            cmd = custom_cmd
            selected_tool = "custom"
        else:
            selected_tool, cmd = self._detect_or_select_tool(compiler)

        try:
            env = os.environ.copy()
            env["PYTHONPATH"] = f"{self.workspace_path}{os.pathsep}{self.workspace_path / 'src'}{os.pathsep}{env.get('PYTHONPATH', '')}"
            process = subprocess.run(
                cmd,
                shell=True,
                cwd=str(self.workspace_path),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=_scan_timeout("CAGENT_VERIFY_TIMEOUT", 60),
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

    def _detect_or_select_tool(self, compiler: str) -> tuple[str, str]:
        """Detect language toolchain in the workspace or use specified compiler."""
        py_exe = f'"{sys.executable}"'
        if compiler != "auto":
            commands = {
                "tsc": "npx --no-install tsc --noEmit",
                "pytest": f"{py_exe} -m pytest -q",
                "cargo": "cargo check",
                "python": f"{py_exe} -m compileall -q .",
                "ruff": f"{py_exe} -m ruff check .",
                "mypy": f"{py_exe} -m mypy .",
                "semgrep": "semgrep --config auto .",
                "bandit": f"{py_exe} -m bandit -r . -q",
            }
            return compiler, commands.get(compiler, compiler)

        # Auto-detection based on project files
        if (self.workspace_path / "tsconfig.json").exists():
            return "tsc", "npx --no-install tsc --noEmit"
        if (self.workspace_path / "Cargo.toml").exists():
            return "cargo", "cargo check"
        if (self.workspace_path / "pytest.ini").exists() or (self.workspace_path / "tests").exists():
            return "pytest", f"{py_exe} -m pytest -q"
        if (self.workspace_path / "pyproject.toml").exists():
            return "python", f"{py_exe} -m compileall -q ."

        # Fallback to python syntax check across workspace
        return "python", f"{py_exe} -m compileall -q ."

    def _parse_error_location(self, output: str, compiler: str) -> tuple[str | None, int | None]:
        """Parse compiler error output to locate the culprit file and line number."""
        # Pattern 1: Python traceback / Pytest (reverse search to get the innermost user frame)
        py_matches = list(re.finditer(r'File "([^"]+)", line (\d+)', output))
        for m in reversed(py_matches):
            fpath, line_str = m.group(1), m.group(2)
            if fpath.startswith("<") or "site-packages" in fpath or "lib" in fpath.lower():
                continue
            return fpath, int(line_str)

        # Pattern 2: TypeScript / GCC style: file.ts(12,5): error TS2322... or file.ts:12:5
        ts_matches = list(re.finditer(r"([a-zA-Z0-9_\-./\\]+\.(?:ts|tsx|js|jsx|py|rs))[:\(](\d+)[:,\)]", output))
        for m in reversed(ts_matches):
            fpath, line_str = m.group(1), m.group(2)
            if not fpath.startswith("<") and "site-packages" not in fpath:
                return fpath, int(line_str)

        # Pattern 3: Cargo: --> src/main.rs:14:5
        cargo_match = re.search(r"-->\s+([a-zA-Z0-9_\-./\\]+\.rs):(\d+):(\d+)", output)
        if cargo_match:
            return cargo_match.group(1), int(cargo_match.group(2))

        return None, None

    def _extract_ast_error_slice(
        self, relative_path: str, line_number: int, context_lines: int = 5
    ) -> str | None:
        """Extract a localized +- context_lines window around the error line."""
        if not relative_path or relative_path.startswith("<"):
            return None
        file_path = self.workspace_path / relative_path
        if not file_path.exists() or not file_path.is_file():
            # Try finding matching filename in workspace
            matches = list(self.workspace_path.rglob(Path(relative_path).name))
            if matches and matches[0].is_file():
                file_path = matches[0]
            else:
                return None

        try:
            with open(file_path, encoding="utf-8", errors="replace") as f:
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
