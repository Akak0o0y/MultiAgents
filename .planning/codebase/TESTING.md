# Testing

**Analysis Date:** 2026-09-04

---

## Framework & Configuration

pytest, configured in `pyproject.toml`:

```toml
[tool.pytest.ini_options]
minversion = "8.0"
addopts = "-ra -q"
testpaths = ["tests"]
pythonpath = ["src"]      # src-layout import without installation
asyncio_mode = "auto"     # bare async def tests need no decorator
python_files = ["test_*.py"]
```

`asyncio_mode = "auto"` means `pytest-asyncio` picks up `async def` tests
automatically — the explicit `@pytest.mark.asyncio` decorators in
`test_mcp.py`, `test_subagents.py`, and `test_browser_agent.py` are redundant but
harmless.

`pytest-cov` is a declared dev dependency, but **no coverage threshold is
configured and CI does not collect coverage**.

---

## Current Status (verified 2026-09-04)

```
pytest tests/unit -q -p no:warnings   → 41 passed
pytest tests/e2e  -q -p no:warnings   →  6 passed
```

Both suites green on Windows with the repo's `.venv`.

---

## Layout

```
tests/
├── conftest.py              # 2 shared fixtures
├── unit/   (13 files, 41 tests)
└── e2e/    (2 files, 6 tests)
```

`tests/unit/` and `tests/e2e/` have no `__init__.py` — pytest rootdir discovery
plus `pythonpath = ["src"]` handles imports.

### Shared fixtures (`tests/conftest.py`)

| Fixture | Yields | Notes |
| --- | --- | --- |
| `temp_workspace` | `Path` to `tempfile.mkdtemp(prefix="cagent_test_ws_")` | Cleaned with `shutil.rmtree(..., ignore_errors=True)` in `finally` |
| `sample_contract` | `ContractData` for a payment webhook | SHA-256 computed inline so the hash is genuine |

pytest's built-in `tmp_path` is used interchangeably with `temp_workspace` across
files — both appear, with no clear rule for which.

---

## What Each File Covers

| File | Focus |
| --- | --- |
| `test_scoring.py` | `calculate_complexity_score` — all three tiers, clamping, custom weights. Expected values are hand-computed in comments (`0.2*0.5 + 0.35*0.6 + … = 0.47`) |
| `test_contracts.py` | SHA-256 determinism (equal input → equal 64-char hash, mutation → different), Pydantic model validation, and `_extract_ast_error_slice` window boundaries |
| `test_regressions.py` | **The most valuable file.** 8 tests pinning four previously-shipped defects — see below |
| `test_skills.py` | Registry singleton contents, claude-mem save/load/search, ECC AST repair, lifecycle dispatch chain |
| `test_skill_loader.py` | `SKILL.md` YAML frontmatter parsing and registry side-effect |
| `test_mcp.py` | In-process client connect/initialize/list_tools, real `run_command` execution, manager aggregation |
| `test_enterprise_features.py` | Security scan smoke, MCTS branch evaluation and selection, DPO/SFT export file creation, visual verifier offline safety |
| `test_rules_repomap.py` | Rulebook discovery, `<active_project_rules>` prompt assembly, Python + TypeScript AST skeleton extraction |
| `test_event_stream.py` | Publish/subscribe ordering, history filtering |
| `test_hermes_protocol.py` | `<thought>/<plan>/<reflection>/<tool_call>` extraction and tag stripping |
| `test_vision_engine.py` | Bounding-box center math, visual diff on byte-size heuristic |
| `test_browser_agent.py` | Full Playwright lifecycle against a `file://` HTML fixture |
| `test_subagents.py` | Research and security subagent dispatch |
| `e2e/test_full_pipeline.py` | `run_contract_pipeline` end-to-end: contract written to disk, manifest hash matches, verification recorded |
| `e2e/test_cli.py` | Typer `CliRunner` over `--help`, `build`, `verify`, `bench` |

---

## Regression Suite — the strongest pattern here

`tests/unit/test_regressions.py` opens by naming the four defects it pins:

```
1. Workers wrote one shared response to every target file.
2. The ECC skill rewrote contract prose and skipped non-interface declarations.
3. docker-compose referenced an undefined service.
4. Security scanners failed silently and reported a clean pass.
```

Its tests assert *behavior that was previously wrong*, not implementation:

- `test_worker_writes_distinct_content_per_target_file` — `len(set(contents)) == len(targets)`
- `test_worker_respects_target_file_language` — a `.ts` target must not receive
  `from typing import` or a `handler =` export; the `.py` sibling must survive
  `compile()`
- `test_ecc_exports_declarations_without_corrupting_prose` — prose and `//`
  comments untouched, real declarations exported exactly once, no `export export`
- `test_security_scanner_failure_is_reported_not_swallowed` — asserts a
  `RuntimeWarning` *and* that `errors == []`, encoding the rule that a coverage
  gap is not a finding
- `test_docker_compose_depends_on_resolves` — parses `docker-compose.yml` and
  asserts `referenced <= services`

`test_bandit_detects_real_vulnerability` is the suite's only true positive-control:
it writes a file using `subprocess.call(cmd, shell=True)` and asserts the scanner
actually flags it. Follow this pattern — a gate test that only checks
`isinstance(passed, bool)` cannot detect a scanner that stopped working.

---

## Mocking Strategy

**Almost no mocking.** The suite prefers real execution against temp directories:
real `subprocess` calls, real file writes, real Playwright, real `ast.parse`.

The two exceptions both use `monkeypatch` on `subprocess.run` in
`test_regressions.py` — one to simulate a scanner producing no output, one to
raise `TimeoutExpired`.

No `unittest.mock`, no HTTP mocking (`responses`/`respx`), no fixture factories.

**The offline mock system substitutes for mocking.** Because `_call_llm` falls
back to `_mock_worker_code` / `_mock_contract_response` whenever no model backend
answers, the whole pipeline is deterministic in CI without any test double. This
is why `tests/e2e/test_full_pipeline.py` can assert on real generated files.

---

## Notable Gaps

- **No test that the two pipeline implementations agree.** `FallbackContractPipeline`
  and the LangGraph `StateGraph` encode the same graph separately; nothing asserts
  equivalence, and `invoke()`/`stream()` duplicate the logic a third time.
- **No FastAPI endpoint tests.** `httpx` is a dev dependency and `TestClient` is
  available, but `src/cagent/main.py` — ~20 endpoints, 1,584 lines — has zero
  direct coverage. The workspace file read/write endpoints are untested.
- **No frontend tests.** No Jest/Vitest/Playwright config; `package.json` scripts
  are `dev`, `build`, `start`, `lint` only. `frontend/app/page.tsx` (3,219 lines)
  is entirely uncovered.
- **Singleton bleed.** `SkillRegistry`, `MCPManager`, `SubagentDispatcher`, and
  `EventStreamBus` are process-wide singletons with no reset fixture.
  `test_skill_loader.py` registers `deploy_guard` into the shared registry, where
  it persists for every later test in the session. `test_event_stream.py` calls
  `bus.clear()` defensively — the only file that does.
- **Environment-dependent assertions.** `test_bandit_detects_real_vulnerability`
  requires bandit installed; `test_browser_agent.py` requires Playwright plus a
  downloaded Chromium and asserts `success is True`, so it fails rather than skips
  where the browser is absent. No `pytest.importorskip` guards anywhere.
- **`test_subagents.py` scans the real `./workspace`** rather than a temp dir, so
  its result depends on whatever generated output happens to be on disk.

---

## Running Tests

```bash
pytest tests/unit -v
pytest tests/e2e -v
pytest tests/unit -q -p no:warnings          # quiet; suppresses semgrep-skip warnings
ruff check src/ tests/
ruff format --check src/ tests/
```

On Windows in this repo, invoke the venv interpreter directly:

```bash
.venv/Scripts/python.exe -m pytest tests/unit -q -p no:warnings
```

CI (`.github/workflows/publish.yml`) runs ruff, then `pytest tests/unit -v`, then
`pytest tests/e2e -v` before any PyPI publish. Tests do not run on push or PR —
**only on release and `workflow_dispatch`**.

---

*Testing analysis: 2026-09-04*

<!-- refreshed: 2026-09-04 -->
