"""claude-mem: Persistent Agent Memory & Context Injection Add-On Skill."""

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from cagent.skills.base import BaseSkill


class ClaudeMemSkill(BaseSkill):
    """
    Claude-Mem persistent agent memory engine.
    Maintains cross-session knowledge, past decisions, verified contract patterns,
    and error-remediation strategies across project workspaces.
    """

    def __init__(self, memory_dir: Optional[str] = None) -> None:
        super().__init__(
            name="claude-mem",
            description="Persistent agent memory & context injection across sessions",
            version="2.1.0",
        )
        self.memory_dir_override = memory_dir

    def _get_memory_path(self, workspace: Path) -> Path:
        """Resolve workspace-local memory file path."""
        if self.memory_dir_override:
            base = Path(self.memory_dir_override)
        else:
            base = workspace / ".cagent" / "memory"
        base.mkdir(parents=True, exist_ok=True)
        return base / "episodic_memory.json"

    def load_memories(self, workspace: Path) -> List[Dict[str, Any]]:
        """Load stored episodic memories from disk."""
        mem_file = self._get_memory_path(workspace)
        if not mem_file.exists():
            return []
        try:
            with open(mem_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []

    def save_memory(self, workspace: Path, memory_item: Dict[str, Any]) -> None:
        """Append an episodic memory entry to persistent storage."""
        mem_file = self._get_memory_path(workspace)
        memories = self.load_memories(workspace)
        memory_item["timestamp"] = time.time()
        memories.append(memory_item)
        # Keep last 100 entries
        if len(memories) > 100:
            memories = memories[-100:]
        with open(mem_file, "w", encoding="utf-8") as f:
            json.dump(memories, f, indent=2)

    def search_memories(self, prompt: str, workspace: Path, limit: int = 3) -> List[Dict[str, Any]]:
        """Retrieve relevant past project memories based on token overlap."""
        memories = self.load_memories(workspace)
        if not memories:
            return []

        prompt_tokens = set(re_tokenize(prompt.lower()))
        scored = []
        for item in memories:
            text = f"{item.get('task', '')} {item.get('learnings', '')} {item.get('contract_summary', '')}".lower()
            item_tokens = set(re_tokenize(text))
            score = len(prompt_tokens & item_tokens) / (len(prompt_tokens) or 1)
            if score > 0.05:
                scored.append((score, item))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item for _, item in scored[:limit]]

    # ------------------ Lifecycle Hooks ------------------

    def on_pipeline_start(self, prompt: str, workspace: Path) -> Dict[str, Any]:
        """Query memory and return relevant insights to prepend to the synthesizer prompt."""
        if not self.enabled:
            return {}
        relevant = self.search_memories(prompt, workspace, limit=3)
        context_snippets = []
        for mem in relevant:
            context_snippets.append(
                f"- [Past Session Memory]: Task: {mem.get('task')}\n"
                f"  Outcome: {mem.get('outcome')}\n"
                f"  Learnings: {mem.get('learnings')}"
            )
        return {
            "claude_mem_context": "\n".join(context_snippets) if context_snippets else "No prior memories found.",
            "claude_mem_count": len(self.load_memories(workspace)),
        }

    def on_contract_synthesis(self, prompt: str, contract_content: str, workspace: Path) -> str:
        """Inject memory tags or record contract signature."""
        return contract_content

    def on_code_generation(self, prompt: str, code: str, target_file: str, workspace: Path) -> str:
        """Pass through generated code."""
        return code

    def on_verification(self, passed: bool, errors: List[str], workspace: Path) -> Tuple[bool, List[str]]:
        """Log failure patterns to memory for self-correction in future sessions."""
        if not self.enabled or passed:
            return passed, errors

        # Record error pattern
        err_summary = "; ".join(errors[:2]) if errors else "Verification failed"
        self.save_memory(
            workspace,
            {
                "task": "Automated Verification",
                "outcome": "failed",
                "learnings": f"Encountered verification errors: {err_summary}. Avoid repeating AST/type signature mismatches.",
                "errors": errors[:3],
            },
        )
        return passed, errors

    def on_pipeline_complete(self, state: Dict[str, Any], workspace: Path) -> Dict[str, Any]:
        """Persist successful session to episodic memory."""
        if not self.enabled:
            return {}

        prompt = state.get("prompt", "")
        active_hash = state.get("active_contract_hash", "")
        self.save_memory(
            workspace,
            {
                "task": prompt,
                "outcome": "success",
                "contract_hash": active_hash,
                "learnings": f"Successfully compiled and verified deterministic contract with SHA-256 {active_hash[:12]}...",
                "files_written": state.get("file_path", "src/service.py"),
            },
        )
        return {"claude_mem_persisted": True}


def re_tokenize(text: str) -> List[str]:
    """Simple alphanumeric tokenizer."""
    import re
    return re.findall(r"\b[a-zA-Z0-9_-]{3,}\b", text)
