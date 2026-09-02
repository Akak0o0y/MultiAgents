"""Cursor & Windsurf Rulebook Discovery and Token-Optimized Repo-Map Engine."""

import ast
import re
from pathlib import Path
from typing import Any, Dict, List, Optional


class RulesEngine:
    """Discovers and parses multi-platform rulebooks (.cursorrules, .windsurfrules, .agentrules)."""

    RULE_FILENAMES = [
        ".agentrules",
        ".cursorrules",
        ".windsurfrules",
        "AGENTS.md",
        "CLAUDE.md",
        "GEMINI.md",
        ".rules",
    ]

    def __init__(self, workspace_path: str = ".") -> None:
        self.workspace = Path(workspace_path)

    def discover_rules(self) -> List[Dict[str, Any]]:
        """Find all rule files in the workspace and root."""
        discovered = []
        for filename in self.RULE_FILENAMES:
            file_path = self.workspace / filename
            if file_path.exists() and file_path.is_file():
                try:
                    content = file_path.read_text(encoding="utf-8", errors="replace").strip()
                    if content:
                        discovered.append({
                            "name": filename,
                            "path": str(file_path),
                            "length_chars": len(content),
                            "content": content,
                        })
                except Exception:
                    pass
        return discovered

    def get_unified_rules_prompt(self) -> str:
        """Combine all discovered rules into a formatted system prompt injection."""
        rules = self.discover_rules()
        if not rules:
            return ""

        sections = []
        for r in rules:
            sections.append(f"### Rulebook: {r['name']}\n{r['content']}")

        return (
            "<active_project_rules>\n"
            + "\n\n".join(sections)
            + "\n</active_project_rules>\n"
        )


class RepoMapGenerator:
    """Generates concise, token-efficient repository AST skeletons (classes, functions, interfaces)."""

    def __init__(self, workspace_path: str = ".") -> None:
        self.workspace = Path(workspace_path)

    def extract_python_skeleton(self, file_path: Path) -> List[str]:
        """Extract classes, methods, and functions using Python AST."""
        try:
            tree = ast.parse(file_path.read_text(encoding="utf-8", errors="replace"))
            signatures = []
            for node in tree.body:
                if isinstance(node, ast.ClassDef):
                    signatures.append(f"class {node.name}:")
                    for sub in node.body:
                        if isinstance(sub, ast.FunctionDef) or isinstance(sub, ast.AsyncFunctionDef):
                            args = [a.arg for a in sub.args.args]
                            signatures.append(f"  def {sub.name}({', '.join(args)})")
                elif isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                    args = [a.arg for a in node.args.args]
                    signatures.append(f"def {node.name}({', '.join(args)})")
            return signatures
        except Exception:
            return []

    def extract_typescript_skeleton(self, file_path: Path) -> List[str]:
        """Extract interfaces, classes, and exported functions using regex."""
        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
            signatures = []
            for line in content.splitlines():
                line_str = line.strip()
                if line_str.startswith(("export interface", "export type", "export class", "export function", "interface ", "class ")):
                    signatures.append(line_str.split("{")[0].strip())
            return signatures
        except Exception:
            return []

    def generate_repo_map(self, max_files: int = 25) -> str:
        """Build the full concise repo map."""
        map_lines = ["<repo_map>"]
        count = 0

        # Scan code files
        candidate_extensions = [".py", ".ts", ".tsx", ".d.ts", ".rs", ".go"]
        for p in self.workspace.rglob("*"):
            if count >= max_files:
                break
            if any(part in p.parts for part in [".git", "node_modules", ".venv", "__pycache__", "dist", "build"]):
                continue

            if p.is_file() and p.suffix in candidate_extensions:
                rel_path = p.relative_to(self.workspace).as_posix()
                if p.suffix == ".py":
                    skel = self.extract_python_skeleton(p)
                else:
                    skel = self.extract_typescript_skeleton(p)

                if skel:
                    map_lines.append(f"File: {rel_path}")
                    for s in skel[:8]:  # Limit top signatures per file
                        map_lines.append(f"  {s}")
                    count += 1

        map_lines.append("</repo_map>")
        return "\n".join(map_lines)
