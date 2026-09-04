"""MultiAgents (contract-agent)

Contract-driven multi-agent software engineering framework with zero-token
deterministic verification and linear context scaling.
"""

from cagent._version import __version__
from cagent.graph.pipeline import create_contract_pipeline, run_contract_pipeline
from cagent.graph.state import ContractData, ProjectState, WorkerManifest

__all__ = [
    "__version__",
    "ContractData",
    "WorkerManifest",
    "ProjectState",
    "create_contract_pipeline",
    "run_contract_pipeline",
]
