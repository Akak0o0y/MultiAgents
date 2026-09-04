# Repository Structure

**Last updated:** 2026-09-04

Where everything lives, and which directories to ignore.

---

## Signal and noise

The repository is much smaller than a file count suggests. Counting Python and
TypeScript files returns roughly **11,449** — but **11,345 of those live in
`.venv/`**. First-party source is about **75 files and 14,000 lines**.

**Source, in four trees:**

```
src/cagent/     the framework          36 files
frontend/       the dashboard           9 source files
tests/          unit + e2e             16 files
scripts/        packaging helpers       2 files
```

**Generated output — not source.** Every `workspace*` directory is a product of
running the tool. Do not read, lint, refactor, or count them as part of the
codebase:

| Directory | What it is |
| --- | --- |
| `workspace/` | The active output directory. Currently holds a generated chess application under `workspace/src/`, plus `workspace/contracts/service.d.ts` |
| `workspace_chess/`, `workspace_uiux/`, `workspace_demo/`, `workspace_test_user/` | Output from earlier runs |
| `workspac/` | A typo directory, created by a mistyped `--workspace` flag |
| `.workspace/` | Hidden variant of the same |

**Also not source:** `.venv/`, `.agents/skills/` (editor plugin definitions),
`.ruff_baseline/` (stale snapshot copies of three source files), `dist/`,
`.pytest_cache/`, `.ruff_cache/`, `MultiAgents.zip`, `paper_arxiv.tar.gz`.

---

## Root

```
MultiAgents/
├── src/cagent/          # the framework
├── frontend/            # Next.js dashboard
├── tests/               # unit + e2e
├── scripts/             # arXiv packaging, DPO training helper
├── docs/                # you are here
├── paper/               # LaTeX research manuscript
├── datasets/            # DPO/SFT distillation output
├── .github/             # workflows, issue and PR templates
├── pyproject.toml       # package metadata + ruff, mypy, pytest config
├── docker-compose.yml   # backend + frontend
├── Dockerfile           # full image, runs `cagent serve`
├── Dockerfile.backend   # slim image, runs uvicorn
├── render.yaml          # Render deployment
├── .env.example         # ~25 documented environment variables
├── bundle_to_zip.py     # repository archiver
├── README.md
└── CONTRIBUTING.md      # the four architectural invariants
```

---

## `src/cagent/` — the framework

```
src/cagent/
├── __init__.py              # public exports
├── cli.py                   #   495 lines — Typer app + 6 sub-apps
├── main.py                  # 1,584 lines — FastAPI server
├── lsp_server.py            #    93 lines — pygls daemon
│
├── graph/                   # orchestration core
│   ├── state.py             #   117 — ProjectState + Pydantic models
│   ├── pipeline.py          #   253 — StateGraph + fallback state machine
│   ├── nodes.py             # 1,573 — node functions, LLM router, offline mocks
│   ├── verifier.py          #   432 — DeterministicVerifier, security scans
│   ├── mcts_engine.py       #   123 — speculative branch scoring
│   ├── subagents.py         #   134 — dispatcher, 4 subagent types
│   ├── event_stream.py      #   145 — action/observation event bus
│   └── hermes_protocol.py   #    86 — <thought>/<tool_call> XML parsing
│
├── sandbox/                 # isolated execution
│   ├── base.py              # AbstractSandboxRunner ABC + ExecutionResult
│   ├── context.py           # get_execution_sandbox() async context manager
│   ├── docker_runner.py     #   150 — Docker, with local subprocess fallback
│   ├── e2b_runner.py        #    92 — E2B cloud sandbox
│   ├── browser_subagent.py  #   242 — Playwright BrowserWebAgent
│   ├── vision_engine.py     #   107 — bounding boxes, visual diff
│   └── visual_verifier.py   #    76 — headless console/hydration audit
│
├── skills/                  # pluggable lifecycle hooks
│   ├── base.py              # BaseSkill ABC, five hooks
│   ├── registry.py          #   101 — singleton registry + dispatchers
│   ├── claude_mem.py        #   145 — episodic memory persistence
│   ├── ecc.py               #   156 — AST repair, TS export normalization
│   └── loader.py            #   100 — SKILL.md discovery and parsing
│
├── mcp/                     # Model Context Protocol
│   ├── protocol.py          #    59 — JSON-RPC 2.0 Pydantic schemas
│   ├── client.py            #   289 — stdio + in-process transports
│   └── manager.py           #   121 — singleton, server registry
│
├── rules/
│   └── engine.py            #   126 — RulesEngine + RepoMapGenerator
│
└── benchmarks/
    ├── swe_runner.py        #   145 — SWE-bench Lite runner
    └── dataset_exporter.py  #    81 — DPO/SFT JSONL export
```

---

## `frontend/`

```
frontend/
├── app/
│   ├── page.tsx        # 3,219 lines — MissionControlDashboard (everything)
│   ├── layout.tsx      #    21 — root layout
│   └── globals.css     #    34 — Tailwind directives + scrollbars
├── components/
│   ├── AmbientOrbs.tsx    # 38 — animated background gradients
│   └── AnimatedBeam.tsx   # 54 — SVG bezier connector
├── hooks/
│   └── usePipelineStream.ts  # 175 — EventSource client (currently unused)
├── package.json, tsconfig.json, tailwind.config.js
├── next.config.js, postcss.config.js, vercel.json
└── Dockerfile, Dockerfile.frontend
```

Only two components have been extracted; all other UI lives inline in `page.tsx`.

---

## `tests/`

```
tests/
├── conftest.py                   # temp_workspace, sample_contract fixtures
├── unit/    (13 files, 41 tests)
│   ├── test_regressions.py       # 204 — pins four previously-shipped defects
│   ├── test_enterprise_features.py
│   ├── test_contracts.py, test_scoring.py, test_skills.py, test_mcp.py
│   ├── test_skill_loader.py, test_rules_repomap.py, test_event_stream.py
│   ├── test_hermes_protocol.py, test_vision_engine.py
│   └── test_browser_agent.py, test_subagents.py
└── e2e/     (2 files, 6 tests)
    ├── test_full_pipeline.py
    └── test_cli.py
```

See [testing.md](testing.md).

---

## Where to make a change

| To change… | Go to |
| --- | --- |
| Pipeline order or routing | `src/cagent/graph/pipeline.py` — **and both branches of the fallback** |
| What an agent actually does | `src/cagent/graph/nodes.py:1107-1573` |
| Offline / no-API-key behavior | `src/cagent/graph/nodes.py:215-1103` (the `_mock_*` functions) |
| Provider routing, or adding a vendor | `src/cagent/graph/nodes.py:40-139` |
| How correctness is decided | `src/cagent/graph/verifier.py` |
| HTTP endpoints | `src/cagent/main.py:97-635` and `1429-1580` |
| Model pricing shown in the UI | `src/cagent/main.py:636-1239` **and** `frontend/app/page.tsx:88-589` (duplicated) |
| Dashboard behavior | `frontend/app/page.tsx:617-1298` |
| CLI surface | `src/cagent/cli.py` |
| State shape | `src/cagent/graph/state.py` |

---

## Reading the large files

Three files dominate by line count, and in each the bulk is data rather than
logic:

- **`graph/nodes.py`** (1,573) — logic is lines 1107-1573. Lines 215-1103 are
  offline mock responses: embedded TypeScript, Python, and a complete HTML
  dashboard as string literals. Lines 40-139 are the ten-branch provider router.
- **`main.py`** (1,584) — lines 636-1239 are the static `MODEL_PRICING_CATALOG`.
  Endpoints are at 97-635 and 1429-1580.
- **`frontend/app/page.tsx`** (3,219) — lines 88-589 are the `MODEL_SPECS`
  pricing table. Logic is 617-1298; the remainder is JSX for ten tabs.

---

## Naming

**Python.** `snake_case` modules and functions, `PascalCase` classes. Graph nodes
carry a `_node` suffix (`worker_node`, `verifier_node`). Private helpers take a
leading underscore (`_call_llm`, `_mock_worker_code`). Classes are suffixed by
role: `…Manager`, `…Engine`, `…Runner`, `…Skill`, `…Dispatcher`.

Two nodes are registered without the `_node` suffix in the LangGraph path
(`complexity_scorer`, `contract_synthesizer`) but appear with it in
`NODE_NAME_MAP`, which is why that map carries both spellings.

**TypeScript.** `PascalCase` components and filenames (`AmbientOrbs.tsx`),
`camelCase` hooks prefixed with `use`, `PascalCase` interfaces with no `I`
prefix (`AgentDef`, `Message`).

Generated *contracts* do use the `I` prefix (`IServiceRequest`,
`IAuthTokenResponse`) — that convention belongs to the synthesized output, not to
dashboard source.

**Generated artifacts** follow a fixed layout inside any workspace:
`contracts/service.d.ts`, `src/service.py`, `tests/test_service.py`, and
optionally `index.html`.
