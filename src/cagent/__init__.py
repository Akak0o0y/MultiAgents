"""MultiAgents (contract-agent)

Contract-driven multi-agent software engineering framework with zero-token
deterministic verification and linear context scaling.
"""

from cagent.graph.pipeline import create_contract_pipeline, run_contract_pipeline
from cagent.graph.state import ContractData, ProjectState, WorkerManifest

__version__ = "2.0.0"
__all__ = [
    "__version__",
    "ContractData",
    "WorkerManifest",
    "ProjectState",
    "create_contract_pipeline",
    "run_contract_pipeline",
]
