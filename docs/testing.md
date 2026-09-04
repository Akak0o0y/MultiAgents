# Testing

**Last updated:** 2026-09-04

How correctness is checked, what is covered, and what is not.

---

## Running the suites

```bash
pytest tests/unit -v
pytest tests/e2e -v
pytest tests/unit -q -p no:warnings     # quiet; suppresses the semgrep-skip warning
```

On Windows, invoke the virtualenv interpreter directly:

```bash
.venv/Scripts/python.exe -m pytest tests/unit -q -p no:warnings
```

**Status at the time of writing:** 57 unit tests and 6 e2e tests, all passing.

Everything runs offline. No API keys, no Docker daemon, and no network access are
required — see [Why there is almost no mocking](#why-there-is-almost-no-mocking).

---

## Configuration

From `pyproject.toml`:

```toml
[tool.pytest.ini_options]
minversion = "8.0"
addopts = "-ra -q"
testpaths = ["tests"]
pythonpath = ["src"]      # src-layout imports without installing
asyncio_mode = "auto"     # bare `async def` tests need no decorator
python_files = ["test_*.py"]
```

Because `asyncio_mode` is `auto`, the explicit `@pytest.mark.asyncio` decorators
in `test_mcp.py`, `test_subagents.py`, and `test_browser_agent.py` are redundant
but harmless.

`pytest-cov` is a declared dev dependency, but no coverage threshold is
configured and CI does not collect coverage.

---

## Fixtures

`tests/conftest.py` provides two:

| Fixture | Yields | Notes |
| --- | --- | --- |
| `temp_workspace` | `Path` to a `cagent_test_ws_` temp directory | Removed in a `finally` block with `ignore_errors=True` |
| `sample_contract` | A `ContractData` for a payment webhook | SHA-256 computed inline, so the hash is real |

pytest's built-in `tmp_path` is used interchangeably with `temp_workspace` across
files. Either is fine; prefer `temp_workspace` when a test needs the cleanup
semantics.

---

## What is covered

| File | Focus |
| --- | --- |
| `test_regressions.py` | Four previously-shipped defects — the most valuable file here |
| `test_scoring.py` | Complexity scoring across all three tiers, clamping, custom weights |
| `test_contracts.py` | SHA-256 determinism, Pydantic validation, error-slice window boundaries |
| `test_skills.py` | Registry contents, memory save/load/search, ECC repair, hook chaining |
| `test_skill_loader.py` | `SKILL.md` frontmatter parsing and registry registration |
| `test_mcp.py` | Client connect/initialize/list, real `run_command` execution, aggregation |
| `test_enterprise_features.py` | Security scan smoke, MCTS evaluation, DPO export, visual verifier |
| `test_rules_repomap.py` | Rulebook discovery, prompt assembly, Python and TypeScript AST skeletons |
| `test_event_stream.py` | Publish/subscribe ordering and history filtering |
| `test_hermes_protocol.py` | XML scratchpad tag extraction and stripping |
| `test_vision_engine.py` | Bounding-box math and visual diff heuristic |
| `test_browser_agent.py` | Full Playwright lifecycle against a `file://` fixture |
| `test_subagents.py` | Research and security subagent dispatch |
| `e2e/test_full_pipeline.py` | End-to-end run: contract on disk, matching manifest hash, verification recorded |
| `e2e/test_cli.py` | `CliRunner` over `--help`, `build`, `verify`, `bench` |

---

## The regression pattern — copy this

`tests/unit/test_regressions.py` opens by naming the defects it exists to
prevent:

```
1. Workers wrote one shared response to every target file.
2. The ECC skill rewrote contract prose and skipped non-interface declarations.
3. docker-compose referenced an undefined service.
4. Security scanners failed silently and reported a clean pass.
```

Each test then asserts *behavior that was previously wrong*, not implementation
detail:

- `test_worker_writes_distinct_content_per_target_file` —
  `len(set(contents)) == len(targets)`
- `test_worker_respects_target_file_language` — a `.ts` target must not receive
  `from typing import` or a `handler =` export, and the `.py` sibling must
  survive `compile()`
- `test_ecc_exports_declarations_without_corrupting_prose` — prose and `//`
  comments untouched, declarations exported exactly once, no `export export`
- `test_security_scanner_failure_is_reported_not_swallowed` — asserts a
  `RuntimeWarning` **and** that `errors == []`, encoding the rule that a coverage
  gap is not a finding
- `test_docker_compose_depends_on_resolves` — parses the compose file and asserts
  `referenced <= services`

`test_bandit_detects_real_vulnerability` is the suite's one true
positive-control: it writes a file using `subprocess.call(cmd, shell=True)` and
asserts the scanner actually flags it.

**When you fix a bug here, add a test in this style** — name the defect in the
docstring, and assert the behavior rather than the mechanism. A gate test that
only checks `isinstance(passed, bool)` cannot detect a scanner that has stopped
working.

---

## Why there is almost no mocking

The suite prefers real execution against temporary directories: real
`subprocess` calls, real file writes, real Playwright, real `ast.parse`. There is
no `unittest.mock` and no HTTP mocking library.

This works because **the offline fallback system is the test double**. When no
model backend answers, `_call_llm` substitutes deterministic built-in responses,
so the entire pipeline produces predictable output with no network. That is why
`e2e/test_full_pipeline.py` can assert on real generated files.

The two exceptions both `monkeypatch` `subprocess.run` in `test_regressions.py` —
one to simulate a scanner producing no output, one to raise `TimeoutExpired`.

---

## Known gaps

Worth knowing before you trust a green run:

- **No FastAPI endpoint tests.** `src/cagent/main.py` — around 20 endpoints and
  1,584 lines — has no direct coverage, including the workspace file read and
  write endpoints flagged in [concerns.md](concerns.md) item 1. `httpx` is
  already a dev dependency, so `TestClient` is available.
- **No frontend tests.** No Jest, Vitest, or Playwright config;
  `package.json` has only `dev`, `build`, `start`, `lint`. The 3,219-line
  `page.tsx` is entirely uncovered.
- **No equivalence test between the two pipeline implementations.** The LangGraph
  graph and `FallbackContractPipeline` encode the same flow separately, and
  `invoke()`/`stream()` duplicate it a third time. Nothing asserts they agree.
- **Singleton bleed.** `SkillRegistry`, `MCPManager`, `SubagentDispatcher`, and
  `EventStreamBus` are process-wide with no reset fixture. `test_skill_loader.py`
  registers a `deploy_guard` skill that then persists for every later test in the
  session. `test_event_stream.py` calls `bus.clear()` defensively — the only file
  that does.
- **Environment-dependent assertions.** `test_bandit_detects_real_vulnerability`
  needs bandit installed; `test_browser_agent.py` needs Playwright plus a
  downloaded Chromium and asserts `success is True`, so it fails rather than skips
  where the browser is absent. No `pytest.importorskip` guards exist.
- **`test_subagents.py` scans the real `./workspace`** instead of a temp
  directory, so its result depends on whatever generated output is on disk.

---

## CI

`.github/workflows/publish.yml` runs ruff, then `pytest tests/unit -v`, then
`pytest tests/e2e -v` before publishing to PyPI.

It triggers on **release and manual dispatch only** — not on push or pull
request. A broken `main` is therefore not caught until publish time. Run the
suites locally before pushing.
