# Architecture

**Last updated:** 2026-09-04

How MultiAgents coordinates agents, and why it is shaped this way.

---

## The core idea

Most multi-agent systems let agents talk to each other. Every agent sees every
other agent's messages, so context grows with the square of the agent count and
coordination cost dominates.

MultiAgents replaces that with a **contract-driven hub-and-spoke** design:

1. A Leader agent synthesizes a formal TypeScript contract and signs it with a
   SHA-256 digest.
2. Each worker agent receives **only its slice** of that contract — never other
   workers' output, never conversational history.
3. Correctness is decided by running real compilers and test suites, not by
   asking a model.
4. When verification fails, the worker gets a **±5-line window** around the
   error, not the whole log or file.

Context therefore grows linearly in the number of agents, and verification costs
nothing in tokens.

### The four invariants

`CONTRIBUTING.md` requires every change to preserve these. They are the design,
not style preferences:

1. **Contracts are the only inter-agent channel.** SHA-256 hashed, verified
   before dispatch. No unstructured agent-to-agent chat.
2. **Verification is native and token-free.** `tsc`, `pytest`, `cargo`, `bandit`
   run in a sandbox. Never ask an LLM whether code compiles.
3. **Context stays linear.** One contract slice per worker; ±5-line AST error
   slices in feedback loops.
4. **No placeholders.** No `# TODO`, no stubbed functions in committed code.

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

Supporting modules: `graph/mcts_engine.py` (speculative branch scoring),
`graph/subagents.py` (specialized dispatch), `graph/event_stream.py`
(action–observation bus), `graph/hermes_protocol.py` (XML scratchpad parsing),
`rules/engine.py` (rulebook discovery and repo mapping), `benchmarks/`
(SWE-bench evaluation, DPO dataset export).

---

## The pipeline

Wired in `src/cagent/graph/pipeline.py`; node bodies in
`src/cagent/graph/nodes.py`.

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

| Node | Location | What it does |
| --- | --- | --- |
| `complexity_scorer_node` | `nodes.py:1107` | Keyword heuristics produce four sub-scores; weighted sum picks a model tier |
| `contract_synthesizer_node` | `nodes.py:1145` | LLM produces the contract; hashed and written to `contracts/service.d.ts` |
| `task_decomposer_node` | `nodes.py:1200` | LLM returns a JSON task list; falls back to a single task on parse failure |
| `worker_node` | `nodes.py:1252` | One generation pass **per target file**; writes each straight to disk |
| `verifier_node` | `nodes.py:1393` | Runs `DeterministicVerifier.run_check()`; increments the iteration counter |
| `refactor_node` | `nodes.py:1418` | Repairs the culprit file using the ±5-line error slice |
| `human_in_the_loop_node` | `nodes.py:1469` | Trips the circuit breaker and records why |
| `finalize_node` | `nodes.py:1482` | Captures `git diff HEAD`; fires skill completion hooks |

### Routing

Two functions decide flow (`pipeline.py:29-53`):

- `should_continue_workers` — keep dispatching while
  `current_task_index < len(tasks)`
- `route_verification_outcome` — pass → finalize; fail with
  `iteration <= max_retries` → refactor; otherwise → human-in-the-loop

With the default `max_retries=2` this allows at most two refactor passes before
escalation, which is the **K ≤ 2** bound the project documents.

### The pipeline exists three times

This is the single most important thing to know before editing the graph.

`create_contract_pipeline()` builds a real LangGraph `StateGraph` with
`MemorySaver` checkpointing **when `langgraph` imports successfully**. When it
does not, `FallbackContractPipeline` (`pipeline.py:56-153`) hand-rolls the same
sequence — and duplicates it again across its `invoke()` and `stream()` methods.

Adding or reordering a node means editing all three, and **no test asserts the
implementations agree**. Which one runs depends only on whether the optional
dependency is installed.

---

## How state flows

`ProjectState` (`src/cagent/graph/state.py:82`) is a `TypedDict` threaded through
every node. Nodes return partial dictionaries that get merged in:

| Group | Fields |
| --- | --- |
| Input | `prompt`, `workspace_path`, `max_retries`, `thread_id` |
| Routing | `complexity_score`, `model_tier`, `weights` |
| Contracts | `contracts`, `active_contract_hash` |
| Tasks | `tasks`, `current_task_index` |
| Output | `manifests` |
| Verification | `verification_results`, `iteration_count`, `circuit_breaker_triggered` |
| Terminal | `hitl_required`, `hitl_reason`, `git_patch`, `status`, `error` |

Structured payloads are Pydantic models: `ContractData`, `TaskDefinition`,
`WorkerManifest`, `VerificationResult`, with enums `ComplexityTier` and
`ContractType`.

**Generated code never enters state.** Workers write directly to
`{workspace}/{target_file}`; the verifier reads the workspace back from disk.
State carries manifests and hashes only — this is what keeps context linear.

Two fields, `code_content` and `file_path`, are returned by `worker_node` and
consumed by the dashboard but are not declared in the TypedDict. See
[concerns.md](concerns.md) item 13.

### Complexity scoring

`calculate_complexity_score()` (`nodes.py:143`) computes:

```
S = 0.20·c_dep + 0.35·c_logic + 0.25·c_schema + 0.20·c_security
```

Each component is clipped to `[0, 1]`. Thresholds: below `0.35` → Tier 1 (Flash),
below `0.75` → Tier 2 (Sonnet), otherwise Tier 3 (Reasoning). The components
themselves come from counting keywords in the prompt, so the score is a cheap
heuristic rather than a semantic judgement. Weights are overridable per run via
`ProjectState["weights"]`.

---

## Key abstractions

**`DeterministicVerifier`** (`graph/verifier.py:264`) is where the zero-token
claim lives. It detects a toolchain from marker files (`tsconfig.json` → tsc,
`Cargo.toml` → cargo, `tests/` → pytest, `pyproject.toml` → `compileall`), runs
it with a 60-second cap, then parses the culprit `file:line` from output using
three regex families — Python tracebacks, TypeScript/GCC style, and cargo's
`-->` markers. `_extract_ast_error_slice()` turns that location into a ±5-line
window. That window, not the file and not the log, is what the refactor node
receives.

**`AbstractSandboxRunner`** (`sandbox/base.py:17`) defines `initialize`,
`write_file`, `read_file`, `exec_cmd`, `apply_patch`, and `cleanup`. Implemented
by `DockerSandboxManager` and `E2BSandboxManager`, selected by the async context
manager `get_execution_sandbox()`. See [integrations.md](integrations.md).

**`BaseSkill` and `SkillRegistry`** (`skills/`) provide five lifecycle hooks:
`on_pipeline_start`, `on_contract_synthesis`, `on_code_generation`,
`on_verification`, `on_pipeline_complete`. The registry dispatches to every
enabled skill, and the content hooks **chain** — each skill's output feeds the
next — so registration order affects results. Two skills ship built in:
`claude-mem` (episodic memory across sessions) and `ecc` (Python AST repair and
TypeScript export normalization).

**Singletons.** `SkillRegistry`, `MCPManager`, `SubagentDispatcher`, and
`EventStreamBus` all use a `_instance` class attribute with `get_instance()`.
None are thread-safe or resettable, which couples tests — see
[testing.md](testing.md).

---

## Entry points

| Entry | Path | Notes |
| --- | --- | --- |
| CLI | `cagent` → `cli.py:cli` | `build`, `verify`, `bench`, `serve`, `export-dpo`, `lsp`, `repomap`; sub-apps `skills`, `mcp`, `browser`, `subagent`, `rules`, `vision` |
| HTTP API | `main.py:app` | ~20 endpoints; run with `uvicorn cagent.main:app` |
| Library | `src/cagent/__init__.py` | Exports `run_contract_pipeline`, `create_contract_pipeline`, `ContractData`, `WorkerManifest`, `ProjectState` |
| LSP | `cagent lsp` → `lsp_server.py` | Acts on `// @cagent:` / `# @cagent:` comments when a file is saved |
| Dashboard | `frontend/app/page.tsx` | Single `MissionControlDashboard` component, ten tabs |

---

## The dashboard

One large client component (`frontend/app/page.tsx`, ~3,200 lines) holding around
35 `useState` hooks. Tabs: workspace/chat, code (Monaco), MCP, skills, vision,
repo-map, subagents, fleet, keys, terminal. Each tab fetches its own data from an
effect keyed on `activeTab`.

**Two streaming paths exist, and only one is used.** The dashboard's
`runPipeline()` posts to `/api/chat` and hand-parses `data:` lines off the
response body. Meanwhile `frontend/hooks/usePipelineStream.ts` is a complete,
typed `EventSource` client for `/api/projects/{id}/stream` that nothing imports.
Both protocols are maintained server-side.

Node names are translated for the UI by `NODE_NAME_MAP` (`main.py:388`), so
renaming a graph node breaks the dashboard unless that map is updated too.

---

## See also

- [structure.md](structure.md) — where each of these modules lives on disk
- [integrations.md](integrations.md) — the provider, sandbox, and MCP layers
- [concerns.md](concerns.md) — the triple-encoded graph, the unused SSE client,
  and other structural risks noted above
