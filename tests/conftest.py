"""Pytest shared fixtures and test configuration."""

import os
import shutil
import tempfile
from pathlib import Path
from typing import Generator

import pytest

from cagent.graph.state import ComplexityTier, ContractData, ContractType


@pytest.fixture
def temp_workspace() -> Generator[Path, None, None]:
    """Provide isolated temporary directory as workspace."""
    temp_dir = tempfile.mkdtemp(prefix="cagent_test_ws_")
    ws_path = Path(temp_dir)
    try:
        yield ws_path
    finally:
        if ws_path.exists():
            shutil.rmtree(ws_path, ignore_errors=True)


@pytest.fixture
def sample_contract() -> ContractData:
    """Sample TypeScript contract instance."""
    content = """export interface IPaymentWebhook {
  id: string;
  amount: number;
  currency: string;
  signature: string;
}

export interface IPaymentProcessor {
  verifySignature(rawBody: string, signature: string): boolean;
  processPayment(event: IPaymentWebhook): Promise<boolean>;
}"""
    import hashlib
    sha = hashlib.sha256(content.encode("utf-8")).hexdigest()
    return ContractData(
        contract_path="contracts/payment.d.ts",
        content=content,
        sha256_hash=sha,
        version="1.0.0",
        contract_type=ContractType.TYPESCRIPT_DTS,
        endpoints=["/webhook/payment"],
        type_definitions=["IPaymentWebhook", "IPaymentProcessor"],
    )
