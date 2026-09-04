# Architecture

**Analysis Date:** 2026-09-04

---

## Pattern

**Contract-driven hub-and-spoke**, deliberately chosen over a conversational mesh.
A Leader agent synthesizes an immutable, SHA-256-signed TypeScript contract;
worker agents each receive only their slice of that contract and never share
conversational history. This is the project's central claim: coordination cost
stays **O(N)** rather than the O(N²) of all-to-all agent chat.

The second load-bearing idea is **zero-token verification**: correctness is
decided by native toolchains (`tsc`, `pytest`, `cargo`, `bandit`) executing in a
sandbox at $0 LLM cost, never by asking a model whether code compiles.

`CONTRIBUTING.md` codifies four invariants any change must preserve:
1. Contracts (SHA-256 hashed) are the only inter-agent channel — no mesh chat.
2. Verification runs native compilers/tests, not LLM judgement.
3. Context stays linear — workers get one contract slice; error feedback is a
   ±5-line AST slice, never full history.
4. No placeholders or `# TODO` in committed code.

---

## Layers

```
CLI (typer)              HTTP/SSE (fastapi)          LSP (pygls)
src/cagent/cli.py        src/cagent/main.py          src/cagent/lsp_server.py
        │                        │                          │
        └────────────┬───────────┴──────────────────────────┘
                     ▼
        Orchestration — src/cagent/graph/
        pipeline.py (graph wiring + fallback state machine)
        nodes.py    (the 8 node functions + LLM router + offline mocks)
        state.py    (ProjectState TypedDict, Pydantic models)
                     │
     ┌───────────────┼────────────────┬─────────────────┐
     ▼               ▼                ▼                 ▼
  Verification    Sandbox          Skills            MCP
  graph/          sandbox/         skills/           mcp/
  verifier.py     docker_runner    registry.py       client.py
                  e2b_runner       claude_mem.py     manager.py
                  browser_subagent ecc.py            protocol.py
                  vision_engine    loader.py
                  visual_verifier
```

Supporting modules: `graph/mcts_engine.py` (speculative branching),
`graph/subagents.py` (specialized dispatch), `graph/event_stream.py`
(action–observation bus), `graph/hermes_protocol.py` (XML scratchpad parsing),
`rules/engine.py` (rulebooks + repo map), `benchmarks/` (SWE-bench, DPO export).

---

## The Pipeline

Defined in `src/cagent/graph/pipeline.py`, nodes in `src/cagent/graph/nodes.py`:

```
complexity_scorer ──► contract_synthesizer ──► task_decomposer ──► worker_node ─┐
                                                                       ▲        │
                                                              (more tasks?)─────┘
                                                                       │
                                                                       ▼
                                                                 verifier_node
                                                                       │
                          ┌────────────────────────┬───────────────────┤
                          ▼                        ▼                   ▼
                    finalize_node           refactor_node      human_in_the_loop
                       (END)                      │                  (END)
                                                  └──► back to verifier_node
```

| Node | File / line | Responsibility |
| --- | --- | --- |
| `complexity_scorer_node` | `nodes.py:1107` | Keyword heuristics → 4 sub-scores → weighted score → tier |
| `contract_synthesizer_node` | `nodes.py:1145` | LLM → contract; SHA-256; writes `contracts/service.d.ts` |
| `task_decomposer_node` | `nodes.py:1200` | LLM → JSON task list; falls back to one task |
| `worker_node` | `nodes.py:1252` | One generation pass **per target file**; writes to disk |
| `verifier_node` | `nodes.py:1393` | `DeterministicVerifier.run_check()`; increments iteration |
| `refactor_node` | `nodes.py:1418` | Repairs using the ±5-line AST slice; rewrites the file |
| `human_in_the_loop_node` | `nodes.py:1469` | Sets `hitl_required`, trips circuit breaker |
| `finalize_node` | `nodes.py:1482` | `git diff HEAD` → `git_patch`; fires skill completion hooks |

**Routing** (`pipeline.py:29-53`):
- `should_continue_workers` — loop while `current_task_index < len(tasks)`
- `route_verification_outcome` — pass → finalize; fail and `iteration <= max_retries` → refactor; else → HITL. With the default `max_retries=2` this yields at most 2 refactor passes, matching the documented **K ≤ 2** bound.

### Dual implementation — a structural hazard

The graph exists **twice**. When `langgraph` imports successfully,
`create_contract_pipeline()` builds a real `StateGraph` with `MemorySaver`
checkpointing. When it does not, `FallbackContractPipeline`
(`pipeline.py:56-153`) hand-rolls the same sequence with `while` loops and
duplicates it a second time across `invoke()` and `stream()`.

**Any change to node order or routing must be made in three places.** There is no
test asserting the two implementations agree.

---

## Data Flow

`ProjectState` (`src/cagent/graph/state.py:82`) is a `TypedDict` threaded through
every node. Nodes return partial dicts that are merged into it. Fields group as:
input (`prompt`, `workspace_path`, `max_retries`, `thread_id`), routing
(`complexity_score`, `model_tier`, `weights`), contracts (`contracts`,
`active_contract_hash`), tasks (`tasks`, `current_task_index`), output
(`manifests`), verification (`verification_results`, `iteration_count`,
`circuit_breaker_triggered`), and terminal (`hitl_required`, `git_patch`,
`status`, `error`).

Pydantic models carry the structured payloads: `ContractData`, `TaskDefinition`,
`WorkerManifest`, `VerificationResult`, plus enums `ComplexityTier`,
`ContractType`.

Two fields — `code_content` and `file_path` — are returned by `worker_node` and
consumed by the frontend but are **not declared** in the `ProjectState` TypedDict.

**Complexity scoring** (`nodes.py:143`):
`S = 0.20·c_dep + 0.35·c_logic + 0.25·c_schema + 0.20·c_security`, each component
clipped to [0,1]. Thresholds: `<0.35` Tier 1 (Flash), `<0.75` Tier 2 (Sonnet),
else Tier 3 (Reasoning). Components come from keyword counting over the prompt.

**Files land on disk, not in state.** Workers write directly to
`{workspace}/{target_file}`; the verifier reads the workspace back. State carries
manifests and hashes, not code bodies — this is what keeps context linear.

---

## Key Abstractions

**`DeterministicVerifier`** (`src/cagent/graph/verifier.py:264`) — auto-detects a
toolchain from marker files (`tsconfig.json`→tsc, `Cargo.toml`→cargo,
`tests/`→pytest, `pyproject.toml`→compileall), runs it with a 60s timeout, parses
the culprit `file:line` from stderr with three regex families (Python traceback,
TS/GCC, cargo `-->`), and extracts a ±5-line window via
`_extract_ast_error_slice`. That slice — not the whole file, not the whole log —
is what the refactor node sees.

**`AbstractSandboxRunner`** (`src/cagent/sandbox/base.py:17`) — ABC with
`initialize`, `write_file`, `read_file`, `exec_cmd`, `apply_patch`, `cleanup`.
Implemented by `DockerSandboxManager` and `E2BSandboxManager`; selected by the
async context manager `get_execution_sandbox()` (`sandbox/context.py`).

**`BaseSkill` + `SkillRegistry`** (`src/cagent/skills/`) — five lifecycle hooks
(`on_pipeline_start`, `on_contract_synthesis`, `on_code_generation`,
`on_verification`, `on_pipeline_complete`). The registry dispatches to all enabled
skills; the content hooks **chain** (each skill's output feeds the next), so skill
order affects results. Built-ins: `claude-mem` (episodic memory) and `ecc` (AST
repair, contract export normalization).

**Singletons.** `SkillRegistry`, `MCPManager`, `SubagentDispatcher`, and
`EventStreamBus` all use a `_instance` class attribute with `get_instance()`.
None are thread-safe or resettable, which couples tests (see `TESTING.md`).

---

## Entry Points

| Entry | Path | Notes |
| --- | --- | --- |
| CLI | `cagent` → `src/cagent/cli.py:cli` | Commands: `build`, `verify`, `bench`, `serve`, `export-dpo`, `lsp`, `repomap`; sub-apps: `skills`, `mcp`, `browser`, `subagent`, `rules`, `vision` |
| HTTP API | `src/cagent/main.py:app` | ~20 endpoints; `uvicorn cagent.main:app` |
| Library | `src/cagent/__init__.py` | Exports `run_contract_pipeline`, `create_contract_pipeline`, `ContractData`, `WorkerManifest`, `ProjectState` |
| LSP | `cagent lsp` → `src/cagent/lsp_server.py` | Watches for `// @cagent:` / `# @cagent:` trigger comments on save |
| Frontend | `frontend/app/page.tsx` | Single `MissionControlDashboard` component, 10 tabs |

---

## Frontend Architecture

One large client component (`frontend/app/page.tsx`, 3,219 lines) holding ~35
`useState` hooks. Tabs: workspace/chat, code (Monaco), MCP, skills, vision,
repomap, subagents, fleet, keys, terminal. Data is fetched per-tab by an effect
keyed on `activeTab`.

**Two independent streaming paths exist:**
- `page.tsx` `runPipeline()` — `POST /api/chat`, reads the response body with
  `reader.read()` and parses `data: ` lines by hand. **This is the path in use.**
- `frontend/hooks/usePipelineStream.ts` — a proper `EventSource` client for
  `/api/projects/{id}/stream`. Fully implemented, typed, and **imported nowhere**.

The backend maps internal node names to UI-facing agent names via `NODE_NAME_MAP`
(`src/cagent/main.py:388`), so renaming a graph node silently breaks the dashboard
unless that map is updated too.

---

*Architecture analysis: 2026-09-04*

<!-- refreshed: 2026-09-04 -->
