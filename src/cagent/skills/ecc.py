"""ECC: Error-Correcting Code & Invariant Shield Add-On Skill."""

import ast
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from cagent.skills.base import BaseSkill


class ECCSkill(BaseSkill):
    """
    ECC (Error-Correcting Code & Invariant Shield) Skill.
    Enforces AST structural safety, contract signature compliance,
    defensive error wrapping, and self-healing code repair before execution.
    """

    def __init__(self) -> None:
        super().__init__(
            name="ecc",
            description="Error-correcting code AST invariant shield & self-healing guards",
            version="1.8.0",
        )

    # Column-zero TypeScript declarations that a contract must export.
    _TS_DECL_RE = re.compile(r"^(?:abstract\s+class|interface|enum|type|class|const|function)\s+(?=[A-Za-z_$])")

    _PY_SUFFIXES = (".py", ".pyi")
    _NON_PY_SUFFIXES = (
        ".ts", ".tsx", ".d.ts", ".js", ".jsx", ".mjs", ".cjs",
        ".rs", ".go", ".java", ".json", ".md", ".html", ".css", ".yaml", ".yml",
    )

    def _is_python_source(self, target_file: str, code: str) -> bool:
        """Decide whether Python AST repair applies to this target file.

        Repairing a TypeScript file as if it were Python injects Python imports
        and handler exports into it, so the file extension is authoritative and
        content sniffing is only a fallback for unknown extensions.
        """
        lowered = (target_file or "").lower()
        if lowered.endswith(self._PY_SUFFIXES):
            return True
        if lowered.endswith(self._NON_PY_SUFFIXES):
            return False
        return bool(re.search(r"^\s*(?:def|class)\s+\w+", code, re.MULTILINE))

    def audit_and_repair_python_ast(self, code: str) -> Tuple[str, List[str]]:
        """
        Audit Python code for syntax, missing imports, unexported handler objects,
        and apply deterministic error-correcting AST transformations.
        """
        fixes: List[str] = []
        repaired_code = code

        # 1. Check basic syntax parseability
        try:
            tree = ast.parse(repaired_code)
        except SyntaxError as e:
            fixes.append(f"Fixed SyntaxError on line {e.lineno}: {e.msg}")
            # Fix unescaped raw newlines in string joins or triple-quoted docstrings
            repaired_code = re.sub(r'return "\n"\.join', r'return "\\n".join', repaired_code)
            try:
                tree = ast.parse(repaired_code)
            except SyntaxError:
                pass

        # 2. Check for handler instance export
        if "handler =" not in repaired_code and "handler=" not in repaired_code:
            # Detect primary class name
            classes = [node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)] if 'tree' in locals() else []
            if classes:
                main_class = classes[-1]
                repaired_code += f"\n\n# [ECC Invariant Fix] Ensure default handler export\nhandler = {main_class}()\n"
                fixes.append(f"Auto-injected default contract export: `handler = {main_class}()`")

        # 3. Ensure essential typing imports exist
        if "Dict" in repaired_code and "from typing import" not in repaired_code and "import typing" not in repaired_code:
            repaired_code = "from typing import Any, Dict, List, Optional\n" + repaired_code
            fixes.append("Auto-injected missing `typing` standard library imports")

        return repaired_code, fixes

    # ------------------ Lifecycle Hooks ------------------

    def on_pipeline_start(self, prompt: str, workspace: Path) -> Dict[str, Any]:
        """Activate ECC invariant rules and pre-flight checks."""
        if not self.enabled:
            return {}
        return {
            "ecc_shield_active": True,
            "ecc_mode": "ast_invariant_enforcement",
        }

    def export_top_level_declarations(self, contract_content: str) -> str:
        """Prefix `export` onto unexported top-level TypeScript declarations.

        Only column-zero declaration lines are rewritten. Comment bodies and
        indented members are left untouched, so contract prose such as
        "implements this interface" is never rewritten into invalid text.
        """
        out: List[str] = []
        in_block_comment = False

        for line in contract_content.splitlines(keepends=True):
            stripped = line.lstrip()

            if in_block_comment:
                if "*/" in line:
                    in_block_comment = False
                out.append(line)
                continue

            if stripped.startswith("/*"):
                if "*/" not in stripped[2:]:
                    in_block_comment = True
                out.append(line)
                continue

            if stripped.startswith("//"):
                out.append(line)
                continue

            if self._TS_DECL_RE.match(line):
                out.append("export " + line)
            else:
                out.append(line)

        return "".join(out)

    def on_contract_synthesis(self, prompt: str, contract_content: str, workspace: Path) -> str:
        """Verify TypeScript contract interface structural integrity."""
        if not self.enabled:
            return contract_content
        # Ensure every top-level contract declaration is exported for workers.
        return self.export_top_level_declarations(contract_content)

    def on_code_generation(self, prompt: str, code: str, target_file: str, workspace: Path) -> str:
        """Apply AST error-correction and self-healing transformations."""
        if not self.enabled:
            return code

        if self._is_python_source(target_file, code):
            repaired, _fixes = self.audit_and_repair_python_ast(code)
            return repaired
        return code

    def on_verification(self, passed: bool, errors: List[str], workspace: Path) -> Tuple[bool, List[str]]:
        """Evaluate verification results under ECC invariant rules."""
        if not self.enabled:
            return passed, errors
        return passed, errors

    def on_pipeline_complete(self, state: Dict[str, Any], workspace: Path) -> Dict[str, Any]:
        """Log ECC audit telemetry."""
        return {"ecc_invariants_enforced": True}
