# Concerns

**Analysis Date:** 2026-09-04

Derived from a full read of all ~75 first-party source files. Ordered by severity.
Every item cites the file and line where it lives.

---

## Security

### 1. Unsanitized path in the workspace file API — arbitrary local read/write

`GET /api/workspace/file` (`src/cagent/main.py:521-585`) joins a caller-supplied
`path` query parameter onto a base directory with no normalization or containment
check, and falls back to `Path(".")`:

```python
target_ws = Path(workspace_path) if workspace_path else Path("./workspace")
for base in [target_ws, Path("./workspace"), Path("./workspace_demo"), Path(".")]:
    target = base / path
    if target.exists() and target.is_file():
        content = target.read_text(encoding="utf-8", errors="replace")
```

A relative path containing `..` segments escapes the workspace. `POST
/api/workspace/file` (`main.py:588-606`) has the same shape for **writes**.

Compounding factors, all in the same process:
- `allow_origins=["*"]` (`main.py:38`) — any web page can issue these requests
- No authentication on any endpoint
- `cagent serve` defaults to `--host 0.0.0.0` (`cli.py:484`)
- `render.yaml` sets `CAGENT_CORS_ORIGINS: "*"` for the deployed service

Fix direction: resolve both base and target, require
`target.resolve().is_relative_to(base.resolve())`, drop the `Path(".")` fallback,
and bind to `127.0.0.1` by default.

### 2. `POST /api/chat` writes caller-supplied keys into the process environment

`src/cagent/main.py:282-286`:

```python
for key_name, key_val in payload.api_keys.items():
    if key_val:
        os.environ[key_name] = key_val
```

The key name is unvalidated, so any environment variable can be set by a request
body — including `PATH`, `PYTHONPATH`, or `CAGENT_DOCKER_IMAGE`. Values persist
process-wide across requests and sessions, so one caller's credentials are used
for the next caller's model calls.

### 3. `run_command` MCP tool executes arbitrary shell

`src/cagent/mcp/client.py:214-229` runs `subprocess.run(cmd, shell=True)` on a
caller-supplied string, reachable unauthenticated via `POST /api/mcp/tools/call`.
This is the tool's stated purpose, but combined with items 1–2 it means the
server offers remote code execution to anything that can reach the port.

### 4. Docker sandbox silently degrades to host execution

`src/cagent/sandbox/docker_runner.py:49-51` catches any Docker failure and sets
`container_id = None`, after which `exec_cmd` runs commands as local subprocesses
on the host. Callers requesting isolation get none, with no signal that isolation
was lost. `docker-compose.yml` additionally mounts `/var/run/docker.sock` into the
backend container.

### 5. Gemini API key travels in a URL query string

`src/cagent/main.py:1366` — `…/v1beta/models?key={gemini_key}`. Query strings are
routinely logged by proxies and servers.

---

## Correctness / Fragility

### 6. The pipeline graph is written three times

`src/cagent/graph/pipeline.py` encodes the same graph in the LangGraph
`StateGraph` (lines 161-210), in `FallbackContractPipeline.invoke()` (59-101), and
again in `FallbackContractPipeline.stream()` (103-153). Adding or reordering a
node requires all three edits, and **no test asserts the implementations agree**.
Which path runs depends only on whether `langgraph` imported.

### 7. Compiler failures are swallowed in `run_deterministic_checks`

`src/cagent/graph/verifier.py:199-259` — the tsc, pytest, and cargo phases each
end in:

```python
except Exception:
    pass
```

A missing toolchain, a crash, or a timeout is indistinguishable from success. This
directly contradicts the careful design immediately above it, where
`report_scanner_incomplete()` raises a `RuntimeWarning` precisely so a gate that
never ran cannot read as a clean pass. The same fix should be applied here.

### 8. `CAGENT_CORS_ORIGINS` is read and then ignored

`src/cagent/main.py:34-41` computes `origins` from the environment, then passes
`allow_origins=["*"]`. The variable is dead, and `.env.example` plus `render.yaml`
both document it as though it works.

### 9. Saving one file writes it to several directories

`POST /api/workspace/file` (`main.py:591-604`) loops over `[req.workspace_path,
./workspace, ./workspace_demo]` and writes the content to **each**, returning a
list of locations. Editing a file in the Monaco tab silently mutates copies in
unrelated workspaces.

### 10. Worker always overwrites `tests/test_service.py`

`src/cagent/graph/nodes.py:1327-1365` writes a fixed Python test file on every
worker run regardless of the task's language or target files. A generated
TypeScript project still receives a Python test asserting a `handler` import from
`src.service`.

### 11. Frontend stage handling is first-event-wins

`frontend/app/page.tsx` `runPipeline()` guards each stage with a
`processedStages` set, so only the *first* worker or verifier event renders. In a
multi-task run, later workers produce no chat output. Stage matching is also
substring-based (`agentKey.includes("verif")`), which couples the UI to node
naming.

### 12. `NODE_NAME_MAP` is an untested rename hazard

`src/cagent/main.py:388-399` translates graph node names into UI agent names.
Renaming a node in `pipeline.py` silently breaks the dashboard; nothing asserts
the map's keys match the registered nodes.

### 13. State fields used but not declared

`worker_node` returns `code_content` and `file_path`
(`nodes.py:1386-1387`); the frontend consumes both. Neither is declared in the
`ProjectState` TypedDict (`state.py:82-117`).

---

## Duplication & Dead Code

### 14. Model pricing maintained in two hand-written copies

`MODEL_PRICING_CATALOG` (`src/cagent/main.py:636-1239`, ~600 lines) and
`MODEL_SPECS` (`frontend/app/page.tsx:88-589`, ~500 lines) describe the same
models with the same prices in different shapes. They will drift.

### 15. A complete, unused SSE client

`frontend/hooks/usePipelineStream.ts` (175 lines) is a fully typed `EventSource`
client for `/api/projects/{id}/stream`. Nothing imports it. The dashboard instead
hand-parses `data:` lines from `/api/chat`. Two SSE protocols are therefore
maintained server-side, only one of which has a client.

### 16. `claude-mem` MCP tools return hardcoded strings

`src/cagent/mcp/client.py:171-209` — the `search`, `timeline`, and
`get_observations` tools return fixed placeholder text mentioning
"#1001 [Feature] Implemented MCP Gateway". They are presented in the UI as a live
memory database. Real memory lives in `skills/claude_mem.py` and is not wired to
these tools.

### 17. Declared-but-unused dependencies

`numpy`, `python-dotenv`, and `gitpython` are hard requirements in
`pyproject.toml` with no corresponding import in `src/cagent/` — git operations
shell out through `subprocess` instead. `clsx` and `tailwind-merge` are likewise
unused in `frontend/`.

### 18. Version disagreement across four files

`pyproject.toml` says `2.2.0`; `src/cagent/__init__.py:10` says `2.0.0`;
`src/cagent/main.py` (app metadata and `/health`) says `2.1.0`;
`src/cagent/cli.py:46` prints `v2.0.0`.

---

## Performance

### 19. Semgrep is opt-in and its absence is the normal case

`_semgrep_enabled()` (`verifier.py:55-64`) defaults to off because the
`p/default` ruleset is fetched over the network and routinely exceeds two minutes.
This was a deliberate, well-documented trade — but it means the default security
posture is bandit-only, and every run emits a `RuntimeWarning`.

### 20. Fixed timeouts regardless of project size

Verification is capped at 60s (`verifier.py:300`) and the individual tsc/pytest/
cargo phases at 30s each. A large workspace times out and, because of item 7,
reports nothing.

### 21. `POST /api/models/live` fans out to five providers per call

Up to 4s+3s+3s+3s+2s of network work with no caching layer; the frontend calls it
on mount and on every key save.

### 22. Single 3,219-line client component

`frontend/app/page.tsx` holds ~35 `useState` hooks in one component, so any state
change re-renders the entire dashboard including the Monaco editor host.

---

## Testing Gaps

See `TESTING.md` for detail. The highest-risk gaps:

- Zero tests for `src/cagent/main.py` (~20 endpoints, 1,584 lines) — including the
  path-handling endpoints in item 1
- Zero frontend tests
- No equivalence test between the two pipeline implementations (item 6)
- Process-wide singletons with no reset fixture, so test order affects results

---

## Repository Hygiene

- Six generated `workspace*` directories are untracked in the working tree,
  including `workspac/` (a typo from a mistyped `--workspace`) and
  `.workspace/`. They are agent output, not source.
- `MultiAgents.zip` (124 KB), `paper_arxiv.tar.gz`, `demo_predictions.jsonl`, and
  `swe_predictions_test.jsonl` are committed build artifacts.
- `.ruff_baseline/` holds snapshot copies of `ecc.py`, `nodes.py`, and
  `verifier.py` — stale duplicates of live source.
- CI runs tests **only on release and `workflow_dispatch`** — never on push or
  pull request, so a broken `main` is not caught until publish time.

---

## What Is Genuinely Well Built

Worth preserving as the reference standard when fixing the above:

- `report_scanner_incomplete()` and the named-exception handling around it
  (`verifier.py:39-124`) — a coverage gap is reported as a warning, never as a
  finding and never as a pass
- `_extract_ast_error_slice()` (`verifier.py:397`) — the ±5-line window that makes
  the linear-context claim real
- `tests/unit/test_regressions.py` — each test names the defect it pins, and
  `test_bandit_detects_real_vulnerability` is a true positive-control
- `ECCSkill._is_python_source()` (`skills/ecc.py:34`) — extension is authoritative,
  content sniffing only a fallback, with the reasoning written in the docstring
- The offline mock system — the entire product is demonstrable and testable with
  zero API keys

---

*Concerns analysis: 2026-09-04*

<!-- refreshed: 2026-09-04 -->
