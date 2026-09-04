"""E2E tests for the cagent Typer CLI."""

from pathlib import Path

from typer.testing import CliRunner

from cagent.cli import cli

runner = CliRunner()


def test_cli_help() -> None:
    """Test CLI root help message."""
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "MultiAgents CLI" in result.output
    assert "build" in result.output
    assert "verify" in result.output
    assert "bench" in result.output
    assert "serve" in result.output


def test_cli_build_command(temp_workspace: Path) -> None:
    """Test cagent build command invocation."""
    result = runner.invoke(
        cli,
        [
            "build",
            "Implement payment webhook signature validation",
            "--workspace",
            str(temp_workspace),
            "--max-retries",
            "1",
        ],
    )
    assert result.exit_code == 0
    assert "Execution Summary" in result.output
    assert (temp_workspace / "contracts" / "service.d.ts").exists()


def test_cli_verify_command(temp_workspace: Path) -> None:
    """Test cagent verify zero-token check."""
    # Write a valid python file
    sample_file = temp_workspace / "valid.py"
    sample_file.write_text("x: int = 42\n", encoding="utf-8")

    result = runner.invoke(
        cli,
        ["verify", "--workspace", str(temp_workspace), "--compiler", "python"],
    )
    assert result.exit_code == 0
    assert "PASS" in result.output


def test_cli_bench_command(temp_workspace: Path) -> None:
    """Test cagent bench benchmark runner."""
    output_jsonl = temp_workspace / "test_predictions.jsonl"
    result = runner.invoke(
        cli,
        [
            "bench",
            "--max-instances",
            "1",
            "--output",
            str(output_jsonl),
        ],
    )
    assert result.exit_code == 0
    assert "Evaluation finished" in result.output
    assert output_jsonl.exists()
