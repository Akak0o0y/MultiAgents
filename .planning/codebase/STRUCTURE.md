# Directory Structure

**Analysis Date:** 2026-09-04

---

## Signal vs. Noise

The repository root is misleading about its own size. A naive source-file count
returns **11,449** Python/TypeScript files; **11,345 of those live in `.venv/`**.
Actual first-party source is **~75 files / ~14,000 lines** across four trees.

**First-party (read these):** `src/cagent/`, `frontend/`, `tests/`, `scripts/`.

**Generated agent output (do not treat as source):** every `workspace*` directory.
These are products of running the tool, not the tool itself:

| Directory | Contents |
| --- | --- |
| `workspace/` | Active output — currently a generated "Elemental Chess" TypeScript app under `workspace/src/` plus `workspace/contracts/service.d.ts` |
| `workspace_chess/`, `workspace_uiux/`, `workspace_demo/`, `workspace_test_user/` | Prior runs |
| `workspac/` | Typo directory from a mistyped `--workspace` flag |
| `.workspace/` | Hidden variant |

**Also not source:** `.venv/`, `.agents/skills/` (claude-mem plugin definitions),
`.ruff_baseline/` (snapshot copies of `ecc.py`, `nodes.py`, `verifier.py`),
`dist/`, `.pytest_cache/`, `.ruff_cache/`, `MultiAgents.zip`, `paper_arxiv.tar.gz`.

---

## Root Layout

```
MultiAgents/
├── src/cagent/          # ← the framework (36 files)
├── frontend/            # ← Next.js dashboard (9 source files)
├── tests/               # ← unit + e2e (16 files)
├── scripts/             # packaging + DPO training helpers
├── paper/               # LaTeX research manuscript
├── datasets/            # DPO/SFT distillation output
├── .github/             # workflows + issue/PR templates
├── pyproject.toml       # package, ruff, mypy, pytest config
├── docker-compose.yml   # backend + frontend
├── Dockerfile           # full image (cagent serve)
├── Dockerfile.backend   # slim image (uvicorn)
├── render.yaml          # Render deploy
├── .env.example         # ~25 documented env vars
├── bundle_to_zip.py     # repo archiver
├── README.md
└── CONTRIBUTING.md      # the four architectural invariants
```

---

## `src/cagent/` — the framework

```
src/cagent/
├── __init__.py              # public exports; __version__ = "2.0.0"
├── cli.py                   # 495 lines — Typer app + 6 sub-apps
├── main.py                  # 1,584 lines — FastAPI server
├── lsp_server.py            # 93 lines — pygls daemon
│
├── graph/                   # orchestration core
│   ├── __init__.py          # re-exports nodes, state, pipeline, verifier
│   ├── state.py             # 117 — ProjectState + Pydantic models
│   ├── pipeline.py          # 253 — StateGraph + FallbackContractPipeline
│   ├── nodes.py             # 1,573 — node fns, LLM router, offline mocks
│   ├── verifier.py          # 432 — DeterministicVerifier, security scans
│   ├── mcts_engine.py       # 123 — speculative branch scoring
│   ├── subagents.py         # 134 — SubagentDispatcher, 4 subagent types
│   ├── event_stream.py      # 145 — action/observation event bus
│   └── hermes_protocol.py   # 86 — <thought>/<tool_call> XML parsing
│
├── sandbox/                 # isolated execution
│   ├── base.py              # AbstractSandboxRunner ABC + ExecutionResult
│   ├── context.py           # get_execution_sandbox() async CM
│   ├── docker_runner.py     # 150 — Docker + local subprocess fallback
│   ├── e2b_runner.py        # 92 — E2B cloud sandbox
│   ├── browser_subagent.py  # 242 — Playwright BrowserWebAgent
│   ├── vision_engine.py     # 107 — bounding boxes, visual diff
│   └── visual_verifier.py   # 76 — headless console/hydration audit
│
├── skills/                  # pluggable lifecycle hooks
│   ├── base.py              # BaseSkill ABC, 5 hooks
│   ├── registry.py          # 101 — singleton registry + dispatchers
│   ├── claude_mem.py        # 145 — episodic memory persistence
│   ├── ecc.py               # 156 — AST repair, TS export normalization
│   └── loader.py            # 100 — SKILL.md discovery + parsing
│
├── mcp/                     # Model Context Protocol
│   ├── protocol.py          # 59 — JSON-RPC 2.0 Pydantic schemas
│   ├── client.py            # 289 — stdio + in-process transports
│   └── manager.py           # 121 — singleton, server registry
│
├── rules/
│   └── engine.py            # 126 — RulesEngine + RepoMapGenerator
│
└── benchmarks/
    ├── swe_runner.py        # 145 — SWE-bench Lite runner
    └── dataset_exporter.py  # 81 — DPO/SFT JSONL export
```

---

## `frontend/`

```
frontend/
├── app/
│   ├── page.tsx        # 3,219 lines — MissionControlDashboard (everything)
│   ├── layout.tsx      # 21 — root layout, forced dark class
│   └── globals.css     # 34 — Tailwind directives + scrollbars
├── components/
│   ├── AmbientOrbs.tsx    # 38 — animated background gradients
│   └── AnimatedBeam.tsx   # 54 — SVG bezier connector with motion
├── hooks/
│   └── usePipelineStream.ts  # 175 — EventSource client (UNUSED)
├── package.json, tsconfig.json, tailwind.config.js,
├── next.config.js, postcss.config.js, vercel.json
├── Dockerfile, Dockerfile.frontend
```

Only two extracted components exist; all other UI lives inline in `page.tsx`.

---

## `tests/`

```
tests/
├── conftest.py                   # temp_workspace, sample_contract fixtures
├── unit/    (13 files)
│   ├── test_regressions.py       # 204 — pins 4 previously-shipped defects
│   ├── test_enterprise_features.py
│   ├── test_contracts.py, test_scoring.py, test_skills.py, test_mcp.py
│   ├── test_skill_loader.py, test_rules_repomap.py, test_event_stream.py
│   ├── test_hermes_protocol.py, test_vision_engine.py
│   ├── test_browser_agent.py, test_subagents.py
└── e2e/
    ├── test_full_pipeline.py     # pipeline against temp workspace
    └── test_cli.py               # Typer CliRunner invocations
```

---

## Key Locations

| To change… | Go to |
| --- | --- |
| Pipeline order or routing | `src/cagent/graph/pipeline.py` — **and both branches of the fallback** |
| What an agent actually does | `src/cagent/graph/nodes.py:1107-1573` |
| Offline / no-API-key behavior | `src/cagent/graph/nodes.py:215-1103` (the `_mock_*` functions) |
| Provider routing / a new LLM vendor | `src/cagent/graph/nodes.py:40-139` |
| How correctness is decided | `src/cagent/graph/verifier.py` |
| HTTP endpoints | `src/cagent/main.py:97-635`, `1429-1580` |
| Model pricing shown in UI | `src/cagent/main.py:636-1239` **and** `frontend/app/page.tsx:88-589` (duplicated) |
| Dashboard behavior | `frontend/app/page.tsx:617-1298` |
| CLI surface | `src/cagent/cli.py` |
| State shape | `src/cagent/graph/state.py` |

---

## Naming Conventions

**Python** — `snake_case` modules and functions, `PascalCase` classes. Graph nodes
are suffixed `_node` (`worker_node`, `verifier_node`); the two exceptions,
`complexity_scorer` and `contract_synthesizer`, are registered without the suffix
in the LangGraph path but *with* it in `NODE_NAME_MAP` aliases — hence that map
carries both spellings. Private helpers take a leading underscore (`_call_llm`,
`_mock_worker_code`, `_parse_error_location`). Managers/engines are suffixed by
role: `…Manager`, `…Engine`, `…Runner`, `…Skill`, `…Dispatcher`.

**TypeScript** — `PascalCase` components and files (`AmbientOrbs.tsx`),
`camelCase` hooks prefixed `use` (`usePipelineStream.ts`), `PascalCase` interfaces
without an `I` prefix in the frontend (`AgentDef`, `Message`, `WorkspaceFile`).
Generated *contracts*, by contrast, do use the `I` prefix (`IServiceRequest`,
`IAuthTokenResponse`) — that convention belongs to the synthesized output, not the
dashboard source.

**Generated artifacts** follow a fixed layout inside any workspace:
`contracts/service.d.ts`, `src/service.py`, `tests/test_service.py`, and
optionally `index.html`.

---

*Structure analysis: 2026-09-04*

<!-- refreshed: 2026-09-04 -->
