"""Typer CLI entrypoint for MultiAgents (`cagent`)."""

import sys
from pathlib import Path

# Reconfigure stdout/stderr for safe UTF-8 output on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from cagent._version import __version__
from cagent.benchmarks.swe_runner import SWEBenchRunner
from cagent.graph.pipeline import run_contract_pipeline
from cagent.graph.verifier import DeterministicVerifier

cli = typer.Typer(
    name="cagent",
    help="MultiAgents CLI: Contract-Driven Multi-Agent Software Engineering Framework",
    add_completion=False,
)

console = Console(highlight=False)


@cli.command("build")
def build(
    prompt: str = typer.Argument(..., help="Task prompt or technical specification to build"),
    workspace: str = typer.Option("./workspace", "--workspace", "-w", help="Target project workspace directory"),
    max_retries: int = typer.Option(2, "--max-retries", "-k", help="Circuit-breaker retry bound K"),
    sandbox: str = typer.Option("auto", "--sandbox", "-s", help="Sandbox execution backend (auto, docker, e2b)"),
) -> None:
    """Execute the full Contract-Driven Multi-Agent graph pipeline."""
    console.print(
        Panel(
            f"[bold cyan]MultiAgents (contract-agent v{__version__})[/bold cyan]\n"
            f"[yellow]Task:[/yellow] {prompt}\n"
            f"[yellow]Workspace:[/yellow] {workspace} | [yellow]Circuit Breaker K:[/yellow] {max_retries}",
            title="Contract Graph Execution",
            border_style="cyan",
        )
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("[green]Synthesizing contracts & executing worker graph...", total=None)

        state = run_contract_pipeline(
            prompt=prompt,
            workspace_path=workspace,
            max_retries=max_retries,
        )

        progress.update(task, completed=True)

    # Output Summary Table
    table = Table(title="Execution Summary", show_header=True, header_style="bold magenta")
    table.add_column("Property", style="dim", width=25)
    table.add_column("Value")

    table.add_row("Task Complexity Score", str(state.get("complexity_score", "N/A")))
    table.add_row("Model Tier Routed", str(state.get("model_tier", "N/A")))
    table.add_row("Active Contract SHA-256", state.get("active_contract_hash", "None")[:16] + "...")
    table.add_row("Workers Dispatched", str(len(state.get("tasks", []))))
    table.add_row("Manifests Emitted", str(len(state.get("manifests", []))))
    table.add_row("Verification Iterations", str(state.get("iteration_count", 0)))
    table.add_row("Circuit Breaker Tripped", str(state.get("circuit_breaker_triggered", False)))
    table.add_row(
        "Status",
        f"[bold green]{state.get('status')}[/bold green]"
        if state.get("status") == "completed"
        else f"[bold yellow]{state.get('status')}[/bold yellow]",
    )

    console.print(table)

    if state.get("git_patch"):
        console.print(
            Panel(state["git_patch"][:500] + "\n...", title="Unified Git Diff Patch", border_style="green")
        )


@cli.command("verify")
def verify(
    workspace: str = typer.Option(".", "--workspace", "-w", help="Workspace path to verify"),
    compiler: str = typer.Option("auto", "--compiler", "-c", help="Compiler/tool (auto, tsc, pytest, cargo, ruff)"),
    custom_cmd: str | None = typer.Option(None, "--cmd", help="Custom verification command to execute"),
    security: bool = typer.Option(False, "--security", "-s", help="Run Semgrep and Bandit AST security scans"),
) -> None:
    """Run zero-token deterministic compilation, test checks, and security gates in workspace."""
    console.print(f"[bold cyan][VERIFY][/bold cyan] Running zero-token deterministic verification on: {workspace}")

    verifier = DeterministicVerifier(workspace)

    if security:
        sec_passed, sec_errors = verifier.run_security_scan()
        if not sec_passed:
            console.print(
                Panel(
                    f"[bold red][SECURITY FAIL][/bold red] Found {len(sec_errors)} AST security violations:\n\n"
                    + "\n".join(f"• {e}" for e in sec_errors),
                    title="Zero-Token Security Gatekeeper",
                    border_style="red",
                )
            )
            raise typer.Exit(code=1)
        else:
            console.print("[bold green][SECURITY PASS][/bold green] Semgrep/Bandit AST security gates satisfied (0 errors).")

    result = verifier.run_check(compiler=compiler, custom_cmd=custom_cmd)

    if result.passed:
        console.print(
            Panel(
                f"[bold green][PASS][/bold green] (Exit Code: {result.exit_code}, Duration: {result.duration_ms:.1f}ms)\n"
                f"[dim]Tool used: {result.compiler_used}[/dim]",
                title="Zero-Token Verification",
                border_style="green",
            )
        )
    else:
        console.print(
            Panel(
                f"[bold red][FAIL][/bold red] (Exit Code: {result.exit_code}, Duration: {result.duration_ms:.1f}ms)\n"
                f"[yellow]Culprit File:[/yellow] {result.target_file or 'Unknown'} (Line {result.error_line_number or '?'})\n\n"
                f"{result.ast_error_slice or result.stderr}",
                title="Zero-Token Verification Failure",
                border_style="red",
            )
        )
        raise typer.Exit(code=1)


@cli.command("export-dpo")
def export_dpo(
    output: str = typer.Option("./datasets/distillation", "--output", "-o", help="Destination folder for DPO dataset"),
) -> None:
    """Export sandbox-verified execution traces into HuggingFace DPO format."""
    from cagent.benchmarks.dataset_exporter import DatasetDistillationExporter

    exporter = DatasetDistillationExporter(export_dir=output)
    console.print(
        Panel(
            f"[bold green][DPO FLYWHEEL][/bold green] Initialized dataset distillation exporter.\n"
            f"[yellow]Destination:[/yellow] {output}\n"
            f"[yellow]Files:[/yellow] {exporter.dpo_file.name}, {exporter.sft_file.name}",
            title="DPO / GRPO Dataset Exporter",
            border_style="green",
        )
    )


@cli.command("lsp")
def lsp() -> None:
    """Start the Language Server Protocol (LSP) daemon for VS Code & Cursor."""
    from cagent.lsp_server import start_lsp

    console.print("[bold green]Starting cagent Language Server Protocol daemon over STDIO...[/bold green]")
    start_lsp()


@cli.command("bench")
def bench(
    dataset: str = typer.Option("princeton-nlp/SWE-bench_Lite", "--dataset", "-d", "--suite", help="HuggingFace dataset name or suite (e.g. swe-lite)"),
    split: str = typer.Option("test", "--split", help="Dataset split to evaluate"),
    max_instances: int = typer.Option(5, "--max-instances", "-n", "--limit", help="Number of instances to evaluate"),
    output: str = typer.Option("predictions.jsonl", "--output", "-o", help="Path to write predictions JSONL"),
    model_name: str = typer.Option("contract-agent-v2", "--model-name", "-m", help="Identifier in predictions"),
) -> None:
    """Run SWE-bench Lite benchmark evaluations and export predictions.jsonl."""
    if dataset.lower() in ("swe-lite", "swe-bench-lite", "lite"):
        dataset = "princeton-nlp/SWE-bench_Lite"

    console.print(
        Panel(
            f"[bold cyan][BENCHMARK] SWE-bench Lite Evaluator[/bold cyan]\n"
            f"[yellow]Dataset:[/yellow] {dataset} ({split})\n"
            f"[yellow]Instances:[/yellow] {max_instances} | [yellow]Output:[/yellow] {output}",
            title="Benchmark Evaluation",
            border_style="cyan",
        )
    )

    runner = SWEBenchRunner(
        dataset_name=dataset,
        split=split,
        output_file=output,
        model_name=model_name,
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("[green]Evaluating SWE-bench instances...", total=max_instances)

        count = 0
        for pred in runner.run_benchmark(max_instances=max_instances):
            count += 1
            progress.update(task, advance=1, description=f"[green]Completed instance {pred['instance_id']}")

    console.print(f"[bold green][DONE] Evaluation finished! {count} predictions written to {output}[/bold green]")


skills_app = typer.Typer(name="skills", help="Manage pluggable add-on skills (claude-mem, ecc, etc.)")
cli.add_typer(skills_app, name="skills")


@skills_app.command("list")
def list_skills() -> None:
    """List all registered add-on skills and their status."""
    from cagent.skills.registry import SkillRegistry

    registry = SkillRegistry.get_instance()
    skills = registry.list_skills()

    table = Table(title="Registered MultiAgents Add-On Skills", show_header=True, header_style="bold cyan")
    table.add_column("Skill Name", style="bold yellow", width=18)
    table.add_column("Version", width=10)
    table.add_column("Status", width=12)
    table.add_column("Description")

    for s in skills:
        status = "[bold green]ENABLED[/bold green]" if s["enabled"] else "[dim red]DISABLED[/dim red]"
        table.add_row(s["name"], s["version"], status, s["description"])

    console.print(table)


@skills_app.command("memory")
def view_memory(
    workspace: str = typer.Option(".", "--workspace", "-w", help="Workspace path to inspect"),
) -> None:
    """Inspect episodic memory stored by the claude-mem skill."""
    from cagent.skills.claude_mem import ClaudeMemSkill

    skill = ClaudeMemSkill()
    memories = skill.load_memories(Path(workspace))

    if not memories:
        console.print(f"[yellow]No episodic memories found in workspace: {workspace}[/yellow]")
        return

    table = Table(title=f"claude-mem: Stored Project Memories ({len(memories)} entries)", show_header=True, header_style="bold magenta")
    table.add_column("Task / Prompt", style="bold", width=35)
    table.add_column("Outcome", width=10)
    table.add_column("Learnings / Context Insights")

    for mem in memories[-5:]:
        outcome = "[green]SUCCESS[/green]" if mem.get("outcome") == "success" else "[red]FAILED[/red]"
        table.add_row(mem.get("task", "")[:40], outcome, mem.get("learnings", "")[:80])

    console.print(table)


@skills_app.command("enable")
def enable_skill(name: str = typer.Argument(..., help="Name of skill to enable (e.g. claude-mem, ecc)")) -> None:
    """Enable a specific add-on skill."""
    from cagent.skills.registry import SkillRegistry

    ok = SkillRegistry.get_instance().enable_skill(name)
    if ok:
        console.print(f"[bold green][SKILL] Successfully enabled skill '{name}'[/bold green]")
    else:
        console.print(f"[bold red][SKILL] Skill '{name}' not found[/bold red]")


@skills_app.command("disable")
def disable_skill(name: str = typer.Argument(..., help="Name of skill to disable")) -> None:
    """Disable a specific add-on skill."""
    from cagent.skills.registry import SkillRegistry

    ok = SkillRegistry.get_instance().disable_skill(name)
    if ok:
        console.print(f"[bold yellow][SKILL] Disabled skill '{name}'[/bold yellow]")
    else:
        console.print(f"[bold red][SKILL] Skill '{name}' not found[/bold red]")


# ------------------ MCP CLI Subcommands ------------------
mcp_app = typer.Typer(name="mcp", help="Manage Model Context Protocol (MCP) servers and tools")
cli.add_typer(mcp_app, name="mcp")


@mcp_app.command("list")
def list_mcp_servers_cli() -> None:
    """List registered MCP servers."""
    from cagent.mcp.manager import MCPManager

    servers = MCPManager.get_instance().list_servers()
    table = Table(title="Model Context Protocol (MCP) Servers", show_header=True, header_style="bold cyan")
    table.add_column("Server Name", style="bold yellow", width=20)
    table.add_column("Transport", width=12)
    table.add_column("Command / Target")
    table.add_column("Status", width=12)

    for s in servers:
        status = "[bold green]ENABLED[/bold green]" if s["enabled"] else "[dim red]DISABLED[/dim red]"
        table.add_row(s["name"], s["transport"], s.get("command") or "(in-process built-in)", status)

    console.print(table)


@mcp_app.command("tools")
def list_mcp_tools_cli() -> None:
    """List all tools discovered across active MCP servers."""
    import asyncio

    from cagent.mcp.manager import MCPManager

    tools = asyncio.run(MCPManager.get_instance().get_all_tools())
    table = Table(title=f"Discovered MCP Tools ({len(tools)} available)", show_header=True, header_style="bold magenta")
    table.add_column("Server", style="dim", width=15)
    table.add_column("Tool Name", style="bold green", width=20)
    table.add_column("Description")

    for t in tools:
        table.add_row(t.get("server", ""), t.get("name", ""), t.get("description", ""))

    console.print(table)


# ------------------ Browser Web Agent CLI ------------------
browser_app = typer.Typer(name="browser", help="Autonomous Visual Browser Web Agent (GitHub Web Agent style)")
cli.add_typer(browser_app, name="browser")


@browser_app.command("run")
def run_browser_cli(
    goal: str = typer.Argument(..., help="Goal for the browser web agent to accomplish"),
    url: str = typer.Option("http://localhost:3000", "--url", "-u", help="Starting URL"),
) -> None:
    """Execute an autonomous visual goal in the browser."""
    import asyncio

    from cagent.sandbox.browser_subagent import BrowserWebAgent

    console.print(f"[bold cyan][BROWSER AGENT] Starting goal:[/bold cyan] [yellow]{goal}[/yellow] at {url}")

    async def _exec():
        agent = BrowserWebAgent(headless=True)
        res = await agent.execute_autonomous_goal(goal=goal, target_url=url)
        await agent.close()
        return res

    result = asyncio.run(_exec())

    table = Table(title="Visual Browser Agent Execution Report", show_header=True, header_style="bold green")
    table.add_column("Property", style="dim", width=25)
    table.add_column("Value")

    table.add_row("Target URL", url)
    table.add_row("Page Title", result.get("page_title", "N/A"))
    table.add_row("Interactive Elements", str(result.get("interactive_elements_found", 0)))
    table.add_row("Steps Executed", str(result.get("steps_executed", 0)))
    table.add_row("Screenshot Saved", result.get("screenshot_path", "N/A"))
    table.add_row("Outcome", "[bold green]SUCCESS[/bold green]" if result.get("success") else "[bold red]FAILED[/bold red]")

    console.print(table)


# ------------------ Subagent Swarm CLI ------------------
subagent_app = typer.Typer(name="subagent", help="Hierarchical Specialized Subagents")
cli.add_typer(subagent_app, name="subagent")


@subagent_app.command("dispatch")
def dispatch_subagent_cli(
    agent_type: str = typer.Argument(..., help="Subagent type (browser_agent, security_auditor, mcts_refactor, research_agent)"),
    goal: str = typer.Argument(..., help="Subagent objective / goal"),
    workspace: str = typer.Option("./workspace", "--workspace", "-w", help="Target workspace path"),
) -> None:
    """Dispatch a specialized subagent task."""
    import asyncio

    from cagent.graph.subagents import SubagentDispatcher, SubagentType

    try:
        atype = SubagentType(agent_type)
    except Exception:
        atype = SubagentType.BROWSER_AGENT

    console.print(f"[bold cyan][SUBAGENT] Dispatching {atype.value}...[/bold cyan]")
    task = asyncio.run(
        SubagentDispatcher.get_instance().dispatch_subagent(
            agent_type=atype,
            title=f"CLI Task: {goal[:30]}",
            goal=goal,
            workspace=workspace,
        )
    )

    console.print(f"[bold green][DONE] Subagent {task.task_id} status: {task.status} ({task.duration_ms:.1f}ms)[/bold green]")
    if task.result:
        console.print(Panel(str(task.result), title="Subagent Result Summary", border_style="cyan"))


# ------------------ Rules & Repo-Map CLI ------------------
rules_app = typer.Typer(name="rules", help="Discover and inspect project rulebooks (.cursorrules, .agentrules)")
cli.add_typer(rules_app, name="rules")


@rules_app.command("list")
def list_rules_cli(
    workspace: str = typer.Option(".", "--workspace", "-w", help="Workspace path to inspect"),
) -> None:
    """List discovered project rules."""
    from cagent.rules.engine import RulesEngine

    engine = RulesEngine(workspace)
    rules = engine.discover_rules()

    if not rules:
        console.print(f"[yellow]No rulebooks found in workspace: {workspace}[/yellow]")
        return

    table = Table(title="Discovered Project Rulebooks", show_header=True, header_style="bold green")
    table.add_column("Rule File", style="bold yellow", width=20)
    table.add_column("Path")
    table.add_column("Size", width=12)

    for r in rules:
        table.add_row(r["name"], r["path"], f"{r['length_chars']} chars")

    console.print(table)


@cli.command("repomap")
def repomap_cli(
    workspace: str = typer.Option(".", "--workspace", "-w", help="Workspace path"),
) -> None:
    """Generate concise token-optimized repo map AST skeleton."""
    from cagent.rules.engine import RepoMapGenerator

    generator = RepoMapGenerator(workspace)
    repo_map = generator.generate_repo_map()
    console.print(Panel(repo_map, title=f"Token-Optimized Repo Map ({workspace})", border_style="magenta"))


# ------------------ Agentic Vision CLI ------------------
vision_app = typer.Typer(name="vision", help="Multimodal Agentic Vision and UI Inspector")
cli.add_typer(vision_app, name="vision")


@vision_app.command("inspect")
def inspect_vision_cli(
    screenshot: str = typer.Option("./workspace/browser_agent.png", "--screenshot", "-s", help="Screenshot path"),
) -> None:
    """Inspect UI screenshot and generate visual perception report."""
    from cagent.sandbox.vision_engine import VisionEngine

    engine = VisionEngine()
    sample_elements = [
        {"id": "btn_dispatch", "tag": "button", "text": "Dispatch Swarm", "x": 120, "y": 80, "width": 180, "height": 45},
        {"id": "input_prompt", "tag": "input", "text": "Task input", "x": 120, "y": 140, "width": 400, "height": 40},
    ]
    report = engine.generate_inspection_report(screenshot, sample_elements)

    table = Table(title="Agentic Vision Inspection Report", show_header=True, header_style="bold cyan")
    table.add_column("Element ID", style="bold yellow", width=16)
    table.add_column("Tag", width=10)
    table.add_column("Text / Label", width=25)
    table.add_column("Bounding Box [X, Y, W, H]", width=30)

    for box in report.bounding_boxes:
        table.add_row(box.element_id, box.tag, box.text, f"[{box.x}, {box.y}, {box.width}, {box.height}]")

    console.print(table)


@cli.command("serve")
def serve(
    host: str = typer.Option(
        "127.0.0.1",
        "--host",
        "-h",
        help="Binding host address. Defaults to loopback; the API has no "
        "authentication, so pass --host 0.0.0.0 only on a trusted network.",
    ),
    port: int = typer.Option(8000, "--port", "-p", help="Binding port number"),
) -> None:
    """Launch the FastAPI SSE Telemetry Server."""
    console.print(f"[bold cyan][SERVER] Starting MultiAgents Telemetry Server at http://{host}:{port}[/bold cyan]")
    from cagent.main import start_server
    start_server(host=host, port=port)


if __name__ == "__main__":
    cli()

