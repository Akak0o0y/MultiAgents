"""Typer CLI entrypoint for MultiAgents (`cagent`)."""

import os
import sys
from pathlib import Path
from typing import Optional

# Reconfigure stdout/stderr for safe UTF-8 output on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import typer
from rich import print as rprint
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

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
            f"[bold cyan]MultiAgents (contract-agent v2.0.0)[/bold cyan]\n"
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
    custom_cmd: Optional[str] = typer.Option(None, "--cmd", help="Custom verification command to execute"),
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
            f"[yellow]Files:[/yellow] cagent_dpo_pairs.jsonl, cagent_sft_traces.jsonl",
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


@cli.command("serve")
def serve(
    host: str = typer.Option("0.0.0.0", "--host", "-h", help="Binding host address"),
    port: int = typer.Option(8000, "--port", "-p", help="Binding port number"),
) -> None:
    """Launch the FastAPI SSE Telemetry Server."""
    console.print(f"[bold cyan][SERVER] Starting MultiAgents Telemetry Server at http://{host}:{port}[/bold cyan]")
    from cagent.main import start_server
    start_server(host=host, port=port)


if __name__ == "__main__":
    cli()

