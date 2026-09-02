"""Hierarchical Subagent Dispatcher for Specialized Swarm Execution."""

import asyncio
import time
import uuid
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from cagent.graph.mcts_engine import MCTSBranchingEngine, SpeculativeBranch
from cagent.graph.verifier import run_security_scan
from cagent.mcp.manager import MCPManager
from cagent.sandbox.browser_subagent import BrowserWebAgent


class SubagentType(str, Enum):
    BROWSER_AGENT = "browser_agent"
    SECURITY_AUDITOR = "security_auditor"
    MCTS_REFACTOR = "mcts_refactor"
    RESEARCH_AGENT = "research_agent"


class SubagentTask(BaseModel):
    task_id: str = Field(default_factory=lambda: f"subagent-{uuid.uuid4().hex[:8]}")
    agent_type: SubagentType
    title: str
    goal: str
    workspace_path: str = "./workspace"
    status: str = "pending"
    result: Optional[Dict[str, Any]] = None
    created_at: float = Field(default_factory=time.time)
    duration_ms: float = 0.0


class SubagentDispatcher:
    """Orchestrates hierarchical subagent spawning, execution, and result merging."""

    _instance: Optional["SubagentDispatcher"] = None

    def __init__(self) -> None:
        self.active_subagents: Dict[str, SubagentTask] = {}

    @classmethod
    def get_instance(cls) -> "SubagentDispatcher":
        """Singleton accessor."""
        if cls._instance is None:
            cls._instance = SubagentDispatcher()
        return cls._instance

    async def dispatch_subagent(
        self,
        agent_type: SubagentType,
        title: str,
        goal: str,
        workspace: str = "./workspace",
        extra_params: Optional[Dict[str, Any]] = None,
    ) -> SubagentTask:
        """Spawn and execute a specialized subagent asynchronously."""
        task = SubagentTask(
            agent_type=agent_type,
            title=title,
            goal=goal,
            workspace_path=workspace,
            status="running",
        )
        self.active_subagents[task.task_id] = task
        start_t = time.time()

        try:
            if agent_type == SubagentType.BROWSER_AGENT:
                target_url = (extra_params or {}).get("url", "http://localhost:3000")
                agent = BrowserWebAgent(headless=True)
                res = await agent.execute_autonomous_goal(goal=goal, target_url=target_url)
                await agent.close()
                task.result = res
                task.status = "completed" if res.get("success") else "failed"

            elif agent_type == SubagentType.SECURITY_AUDITOR:
                passed, findings = run_security_scan(workspace)
                task.result = {
                    "passed": passed,
                    "findings_count": len(findings),
                    "findings": findings,
                }
                task.status = "completed" if passed else "warning"

            elif agent_type == SubagentType.MCTS_REFACTOR:
                engine = MCTSBranchingEngine(max_branches=3)
                branches = [
                    SpeculativeBranch(
                        branch_id="b1",
                        strategy_name="ast_minimal",
                        prompt_modifier="minimal edits",
                        files_written=["src/service.py"],
                    ),
                    SpeculativeBranch(
                        branch_id="b2",
                        strategy_name="ast_defensive",
                        prompt_modifier="defensive guards",
                        files_written=["src/service.py"],
                    ),
                ]
                evaluated = []
                for b in branches:
                    evaluated.append(await engine.evaluate_branch(b, workspace))
                winner = await engine.select_and_merge_winning_branch(evaluated, workspace)
                task.result = {
                    "winning_branch": winner.branch_id if winner else "none",
                    "composite_score": winner.composite_score if winner else 0.0,
                    "branches_evaluated": len(evaluated),
                }
                task.status = "completed"

            elif agent_type == SubagentType.RESEARCH_AGENT:
                mcp_mgr = MCPManager.get_instance()
                tools = await mcp_mgr.get_all_tools()
                task.result = {
                    "tools_discovered": len(tools),
                    "tools": [t.get("name") for t in tools],
                    "summary": f"Discovered {len(tools)} tools across MCP servers for research goal: {goal}",
                }
                task.status = "completed"

        except Exception as e:
            task.result = {"error": str(e)}
            task.status = "failed"

        task.duration_ms = (time.time() - start_t) * 1000
        return task

    def list_subagents(self) -> List[Dict[str, Any]]:
        """List active and historical subagent tasks."""
        return [task.model_dump() for task in self.active_subagents.values()]
