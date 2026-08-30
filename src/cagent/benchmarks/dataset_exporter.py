"""Automated DPO & GRPO Distillation Flywheel for local 7B model training."""

import json
import os
from pathlib import Path
import time
from typing import Any, Dict, List, Optional


class DatasetDistillationExporter:
    """Exports verification-positive traces (ExitCode 0) vs. rejected attempts into DPO/ShareGPT format."""

    def __init__(self, export_dir: str = "./datasets/distillation"):
        self.export_dir = Path(export_dir)
        self.export_dir.mkdir(parents=True, exist_ok=True)
        self.dpo_file = self.export_dir / "cagent_dpo_pairs.jsonl"
        self.sft_file = self.export_dir / "cagent_sft_traces.jsonl"

    def log_dpo_pair(
        self,
        prompt: str,
        contract: str,
        chosen_solution: Dict[str, Any],
        rejected_solution: Dict[str, Any],
        task_metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Logs a Direct Preference Optimization (DPO) training sample:

        - Chosen: Passed all zero-token compiler and security gates (Score ~ 1.0)
        - Rejected: Failed compiler/tests or had contract drift
        """
        system_instruction = (
            "You are an expert contract-driven software engineering agent. "
            "Implement the given requirements strictly conforming to the SHA-256 signed schema."
        )

        sample = {
            "id": f"dpo_{int(time.time() * 1000)}",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "system": system_instruction,
            "prompt": f"Contract Interface:\n{contract}\n\nTask Specification:\n{prompt}",
            "chosen": [
                {"role": "assistant", "content": chosen_solution.get("code", "")}
            ],
            "rejected": [
                {"role": "assistant", "content": rejected_solution.get("code", "")}
            ],
            "metadata": {
                "chosen_score": chosen_solution.get("score", 1.0),
                "rejected_score": rejected_solution.get("score", 0.0),
                "task_metadata": task_metadata or {},
            },
        }

        with open(self.dpo_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(sample, ensure_ascii=False) + "\n")

    def log_sft_sample(
        self,
        prompt: str,
        contract: str,
        final_code: str,
        ast_exports: Optional[List[str]] = None,
    ) -> None:
        """Logs a high-purity Supervised Fine-Tuning (SFT) trajectory."""
        sample = {
            "conversations": [
                {
                    "from": "human",
                    "value": f"Contract:\n{contract}\n\nObjective:\n{prompt}",
                },
                {
                    "from": "gpt",
                    "value": final_code,
                },
            ],
            "ast_exports": ast_exports or [],
        }

        with open(self.sft_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(sample, ensure_ascii=False) + "\n")
