# Known Issues and Technical Debt

**Last updated:** 2026-09-04

**Status: 20 of 22 findings resolved.** One is unchanged by design, one is
partially addressed. Each entry below records what was wrong, what changed, and
where the fix is pinned by a test.

Verification at the time of writing: `ruff check src tests` clean (was 423
errors), 63 tests passing (57 unit, 6 e2e).

---

## Security — all resolved

### 1. Unsanitized path in the workspace file API — RESOLVED

`GET`/`POST /api/workspace/file` joined a caller-supplied path onto a base
directory with no containment check, and the read path also searched
`Path(".")`, so `../` segments reached any file the server could touch.

**Fixed:** `resolve_within()` (`main.py`) resolves base and target and requires
the target to sit under the base; the `Path(".")` fallback and the cross-workspace
search are gone. `cagent serve` now defaults to `--host 127.0.0.1`, and
`CAGENT_CORS_ORIGINS` is honoured (see item 8).
**Pinned by:** `test_workspace_read_rejects_traversal` (3 cases),
`test_workspace_write_rejects_traversal` in `tests/unit/test_hardening.py`.

### 2. `POST /api/chat` wrote arbitrary environment variables — RESOLVED

The key *name* came straight from the request body, so a caller could set `PATH`,
`PYTHONPATH`, or `CAGENT_DOCKER_IMAGE`.

**Fixed:** names are checked against `ALLOWED_RUNTIME_KEYS` (13 provider
credentials); anything else returns HTTP 400.
**Pinned by:** `test_chat_rejects_unlisted_environment_keys`,
`test_chat_accepts_listed_provider_keys`.

### 3. `run_command` MCP tool executed arbitrary shell — RESOLVED

Reachable unauthenticated through `POST /api/mcp/tools/call`.

**Fixed:** the tool is still advertised but refuses to execute unless
`CAGENT_ENABLE_SHELL_TOOL` is set, returning an explanatory `isError` result.
**Pinned by:** `test_run_command_is_disabled_by_default` in `tests/unit/test_mcp.py`.

### 4. Docker sandbox degraded to host execution silently — RESOLVED

A Docker failure set `container_id = None` and commands then ran on the host with
no signal that isolation had been lost.

**Fixed:** the fallback emits a `RuntimeWarning`, `DockerSandboxManager.isolated`
records the real state, `ExecutionResult.isolated` carries it to callers, and
`CAGENT_REQUIRE_SANDBOX=1` turns the fallback into a hard failure.

### 5. Gemini API key in a URL query string — RESOLVED

**Fixed:** the key travels in an `x-goog-api-key` header.

---

## Correctness — all resolved

### 6. The pipeline graph was written three times — RESOLVED

The same flow lived in the LangGraph `StateGraph`, in
`FallbackContractPipeline.invoke()`, and again in `.stream()`.

**Fixed:** a single `PIPELINE_NODES` registry now feeds both. The LangGraph build
iterates it, and the fallback's `invoke()` and `stream()` both drive one `_run()`
generator that dispatches only through the registry.
**Pinned by:** `test_fallback_pipeline_executes_only_registered_nodes`,
`test_fallback_invoke_and_stream_share_one_implementation`.

### 7. Compiler failures were swallowed — RESOLVED

The tsc, pytest, and cargo phases of `run_deterministic_checks` each ended in
`except Exception: pass`, so a missing toolchain looked like a clean compile.

**Fixed:** `report_check_incomplete()` mirrors the existing
`report_scanner_incomplete()` design — named exception types, a `RuntimeWarning`
per phase, and a coverage gap never reported as either a finding or a pass.

### 8. `CAGENT_CORS_ORIGINS` was read and ignored — RESOLVED

**Fixed:** the parsed origins are passed to the middleware. A literal `*` is
honoured but drops `allow_credentials`, which the CORS spec forbids combining.

### 9. Saving one file wrote it to three workspaces — RESOLVED

**Fixed:** only the requested workspace is written, and `locations` returns the
single path.
**Pinned by:** `test_workspace_write_stays_in_one_workspace`.

### 10. Worker always overwrote `tests/test_service.py` — RESOLVED

The Python scaffold was written on every run regardless of language, so generated
TypeScript projects received a Python test importing `src.service`.

**Fixed:** written only when the task actually produced Python, and never over an
existing file.
**Pinned by:** `test_no_python_scaffold_for_typescript_only_task`,
`test_python_task_still_gets_scaffold`, `test_existing_test_suite_is_not_clobbered`.

### 11. Dashboard showed only the first worker — RESOLVED

A `processedStages` guard meant later workers and later verifier verdicts never
rendered.

**Fixed:** the worker and verifier branches are ungated, so every event in a
multi-task run and every pass of the refactor loop appears.

### 12. `NODE_NAME_MAP` could drift from the graph — RESOLVED

**Fixed:** hoisted from a local inside `chat_endpoint` to module scope so it can be
asserted against the node registry.
**Pinned by:** `test_node_name_map_covers_every_pipeline_node`.

### 13. Two state fields used but never declared — RESOLVED

**Fixed:** `code_content` and `file_path` are declared in `ProjectState`, and
`initial_project_state()` seeds them.

---

## Duplication and dead code — all resolved

### 14. Model pricing kept in two hand-written copies — RESOLVED

**Fixed:** the client-side `MODEL_SPECS` table and its derived
`DEFAULT_MODELS_FALLBACK` are gone — 510 lines removed from
`frontend/app/page.tsx`. The dashboard seeds from `GET /api/models/catalog` on
mount and refines with `POST /api/models/live`. `MODEL_PRICING_CATALOG` in
`main.py` is now the only copy.

### 15. A complete, unused SSE client — RESOLVED

**Fixed:** `frontend/hooks/usePipelineStream.ts` deleted (175 lines, zero
importers). It remains in git history if the `/api/projects/{id}/stream` protocol
is revived.

### 16. `claude-mem` MCP tools returned hardcoded strings — RESOLVED

`search`, `timeline`, and `get_observations` returned fixed placeholder text while
the dashboard presented them as a live memory database.

**Fixed:** all three read the real episodic store through `ClaudeMemSkill`, honour
a `workspace` argument, and report honestly when nothing matches.
**Pinned by:** `test_claude_mem_tools_read_real_memory`.

### 17. Declared but unused dependencies — RESOLVED

**Fixed:** `numpy`, `python-dotenv`, and `gitpython` removed from
`pyproject.toml`; `clsx` and `tailwind-merge` removed from
`frontend/package.json`. Each was confirmed to have no import.

### 18. Four files disagreed about the version — RESOLVED

**Fixed:** `src/cagent/_version.py` is the single source. `__init__.py`,
`main.py`, `cli.py`, and hatchling (`[tool.hatch.version]`) all read it;
`pyproject.toml` declares `dynamic = ["version"]`.

---

## Performance

### 19. Semgrep is opt-in — UNCHANGED, BY DESIGN

`_semgrep_enabled()` defaults to off because the `p/default` ruleset is fetched
over the network and routinely exceeds two minutes. The trade-off is deliberate,
the skip is announced via `RuntimeWarning` rather than hidden, and the behaviour
is pinned by `test_semgrep_opt_in_is_reported_when_disabled`. Changing it would
break that contract for no safety gain — bandit still runs unconditionally.

### 20. Fixed timeouts regardless of project size — RESOLVED

**Fixed:** every phase is env-tunable — `CAGENT_VERIFY_TIMEOUT` (60s),
`CAGENT_TSC_TIMEOUT`, `CAGENT_PYTEST_TIMEOUT`, `CAGENT_CARGO_TIMEOUT` (30s each),
alongside the existing scanner budgets. A timeout is now reported (item 7) rather
than swallowed.

### 21. `POST /api/models/live` had no caching — RESOLVED

**Fixed:** a TTL cache (`CAGENT_MODELS_CACHE_TTL`, default 300s) keyed by a
SHA-256 digest of the supplied credentials, so different keys never share a result
and the credentials themselves are never stored.

### 22. A single 3,219-line client component — PARTIALLY RESOLVED

**Reduced to ~2,700 lines** by removing the duplicated pricing table (item 14).
The component is still one file holding roughly 35 `useState` hooks, and the ten
tab bodies have not been extracted into `frontend/components/`. That split is
worth doing behind frontend tests, which do not exist yet.

---

## Testing gaps — largely closed

`tests/unit/test_hardening.py` adds 14 tests covering the endpoints that had none.
`tests/unit/test_mcp.py` gained 2. The suite is 63 tests, up from 47.

Still open:

- **No frontend tests.** No Jest, Vitest, or Playwright config. This is the main
  blocker for finishing item 22.
- **Process-wide singletons with no reset fixture**, so test order can still
  affect results.

---

## Repository hygiene — resolved

- **CI now runs on every push and pull request** (`.github/workflows/ci.yml`):
  ruff plus unit and e2e tests on Python 3.10 and 3.12, and a frontend build job.
  Previously tests ran only on release and manual dispatch.
- **Lint is clean.** `ruff check src tests` reports zero errors, down from 423 —
  meaning the existing `publish.yml` lint gate was failing before this pass.
- **Generated output is no longer tracked.** `workspace/` and `workspace_demo/`,
  plus `MultiAgents.zip`, `paper_arxiv.tar.gz`, and the two prediction JSONL
  files, were removed from the index (kept on disk) and added to `.gitignore`
  along with `workspace_*/`, `workspac/`, `.workspace/`, and `.ruff_baseline/`.

Not gated yet: `ruff format --check` would rewrite 34 files. Run
`ruff format src tests` in a dedicated commit, then add the step to `ci.yml`.

---

## What is genuinely well built

The reference standard the fixes above were written against:

- **`report_scanner_incomplete()`** (`verifier.py`) — a coverage gap is a warning,
  never a finding and never a pass. Item 7's fix is a direct copy of this design.
- **`_extract_ast_error_slice()`** (`verifier.py`) — the ±5-line window that makes
  the linear-context claim real.
- **`tests/unit/test_regressions.py`** — every test names the defect it pins, and
  `test_bandit_detects_real_vulnerability` is a true positive-control rather than a
  smoke test. `test_hardening.py` follows the same convention.
- **`ECCSkill._is_python_source()`** (`skills/ecc.py`) — extension is
  authoritative, content sniffing is only a fallback, reasoning in the docstring.
- **The offline fallback system** — the product stays demonstrable and testable
  with zero API keys, which is why CI is fast and hermetic.
