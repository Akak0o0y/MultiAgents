"""Unit tests for contract hashing, manifests, and AST verifier slicing."""

from pathlib import Path
import pytest

from cagent.graph.nodes import calculate_sha256
from cagent.graph.state import ContractData, ContractType, WorkerManifest
from cagent.graph.verifier import DeterministicVerifier


def test_sha256_hash_determinism() -> None:
    """Test cryptographic SHA-256 computation is deterministic and changes on mutation."""
    content1 = "export interface User { id: string; name: string; }"
    content2 = "export interface User { id: string; name: string; }"
    content3 = "export interface User { id: string; name: string; email: string; }"

    hash1 = calculate_sha256(content1)
    hash2 = calculate_sha256(content2)
    hash3 = calculate_sha256(content3)

    assert hash1 == hash2
    assert len(hash1) == 64
    assert hash1 != hash3


def test_contract_data_model(sample_contract: ContractData) -> None:
    """Test ContractData Pydantic validation."""
    assert sample_contract.contract_path == "contracts/payment.d.ts"
    assert sample_contract.contract_type == ContractType.TYPESCRIPT_DTS
    assert len(sample_contract.sha256_hash) == 64
    assert "IPaymentWebhook" in sample_contract.type_definitions


def test_worker_manifest_serialization() -> None:
    """Test WorkerManifest model serialization."""
    manifest = WorkerManifest(
        agent_id="worker-1",
        task_id="task-core",
        active_contract_hash="abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
        files_written=["src/payment.py"],
        ast_exports=["verify_signature", "process_payment"],
        dependencies_installed=["cryptography"],
        deterministic_check_passed=True,
        execution_time_ms=145.2,
    )
    dumped = manifest.model_dump()
    assert dumped["agent_id"] == "worker-1"
    assert dumped["deterministic_check_passed"] is True
    assert "src/payment.py" in dumped["files_written"]


def test_ast_error_slice_extraction(temp_workspace: Path) -> None:
    """Test +-5 AST line error slice extraction around failing line."""
    sample_code = """# Python sample module
import os
import sys

def calculate_total(items):
    total = 0
    for item in items:
        total += item['price'] * item['quantity']
        if total > 1000:
            raise ValueError("Limit exceeded")
    return total

def run():
    print(calculate_total([]))
"""
    file_path = temp_workspace / "calculator.py"
    file_path.write_text(sample_code, encoding="utf-8")

    verifier = DeterministicVerifier(str(temp_workspace))
    # Request line 10 (the raise line)
    error_slice = verifier._extract_ast_error_slice("calculator.py", 10, context_lines=3)

    assert error_slice is not None
    assert "Lines 7-13" in error_slice
    assert ">>>   10 |             raise ValueError" in error_slice
    assert "calculator.py" in error_slice
