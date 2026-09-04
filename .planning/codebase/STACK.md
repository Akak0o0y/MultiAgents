# Technology Stack

**Analysis Date:** 2026-09-04
**Project:** `contract-agent` (MultiAgents) — CLI `cagent` v2.2.0

---

## Overview

A Python-first framework with a separate TypeScript dashboard. Two independently
installable/runnable halves that talk over HTTP + Server-Sent Events:

| Half | Language | Entry point | Default port |
| --- | --- | --- | --- |
| Backend / framework | Python ≥3.10 | `src/cagent/cli.py`, `src/cagent/main.py` | 8000 |
| Frontend dashboard | TypeScript / React | `frontend/app/page.tsx` | 3000 |

---

## Backend

**Language & runtime:** Python `>=3.10` (`pyproject.toml`), classifiers cover 3.10–3.12.
Docker images pin `python:3.11-slim` (`Dockerfile`, `Dockerfile.backend`);
`render.yaml` pins `PYTHON_VERSION 3.10.0`.

**Build system:** `hatchling`. Wheel packages `src/cagent` only
(`[tool.hatch.build.targets.wheel]`). Console script: `cagent = "cagent.cli:cli"`.

**Core dependencies** (`pyproject.toml` `[project].dependencies`):

| Package | Role in this codebase |
| --- | --- |
| `typer[all]>=0.12.0` | CLI framework — `src/cagent/cli.py` and its 6 sub-apps |
| `rich>=13.7.0` | All CLI output: `Panel`, `Table`, `Progress` |
| `langgraph>=0.2.0` | `StateGraph` pipeline in `src/cagent/graph/pipeline.py` — **optional at runtime** |
| `langchain-core>=0.2.0` | Transitive support for langgraph |
| `litellm>=1.40.0` | Universal LLM router in `src/cagent/graph/nodes.py` — **optional at runtime** |
| `pydantic>=2.7.0` | Every model in `src/cagent/graph/state.py`, `mcp/protocol.py`, `sandbox/base.py` |
| `fastapi>=0.111.0` | Telemetry/studio server, `src/cagent/main.py` |
| `uvicorn[standard]>=0.30.0` | ASGI server, `start_server()` in `src/cagent/main.py` |
| `e2b-code-interpreter>=1.0.0` | Cloud sandbox, `src/cagent/sandbox/e2b_runner.py` |
| `numpy>=1.26.0` | Declared; no direct import found in `src/cagent/` |
| `datasets>=2.19.0` | SWE-bench loading, `src/cagent/benchmarks/swe_runner.py` |
| `docker>=7.0.0` | Local sandbox, `src/cagent/sandbox/docker_runner.py` |
| `sse-starlette>=2.1.0` | `EventSourceResponse` — **optional**, guarded by `HAS_SSE_STARLETTE` |
| `python-dotenv>=1.0.0` | Declared; env is read via `os.getenv` directly |
| `gitpython>=3.1.40` | Declared; git is actually shelled out via `subprocess` |

**Optional extras:**

- `enterprise` — `semgrep`, `bandit`, `pygls`, `playwright`
- `dev` — the enterprise set plus `pytest`, `pytest-asyncio`, `pytest-cov`, `ruff`, `mypy`, `pre-commit`, `httpx`

**Graceful-degradation pattern.** Several "required" dependencies are wrapped in
`try/except ImportError` and the code runs without them:

- `langgraph` → `FallbackContractPipeline` (`src/cagent/graph/pipeline.py:56`)
- `litellm` → offline mock responses (`src/cagent/graph/nodes.py:12`)
- `sse_starlette` → raw `StreamingResponse` (`src/cagent/main.py:15`)
- `pygls` / `lsprotocol` → LSP disabled with a message (`src/cagent/lsp_server.py:8`)
- `playwright` → browser/vision features return errors instead of crashing

---

## Frontend

**Framework:** Next.js `14.2.4` App Router, React `18.3.1`, TypeScript `5.4.5`
(`frontend/package.json`). `next.config.js` sets `reactStrictMode: true` and
`output: "standalone"`.

**Dependencies:**

| Package | Role |
| --- | --- |
| `@monaco-editor/react ^4.6.0` | Code editor tab; loaded via `next/dynamic` with `ssr: false` |
| `framer-motion ^11.2.10` | Tab transitions, agent cards, `frontend/components/AnimatedBeam.tsx` |
| `lucide-react ^0.395.0` | All iconography (~25 icons imported in `page.tsx`) |
| `tailwindcss ^3.4.4` | Styling; `darkMode: "class"` |
| `clsx`, `tailwind-merge` | Declared in `package.json`; not imported by current source |

**TypeScript config** (`frontend/tsconfig.json`): `strict: true`, `target: es5`,
`moduleResolution: "bundler"`, path alias `@/*` → `./*`.

**Tailwind theme** (`frontend/tailwind.config.js`) defines two named palettes the
UI toggles between — `vs.*` (VS Code Dark) and `claude.*` (warm ivory) — plus four
custom keyframe animations (`orbFloat1..3`, `beamPulse`).

---

## Tooling & Configuration

**Linting/formatting:** Ruff, `line-length = 100`, `target-version = "py310"`.
Rule set `E, W, F, I, C4, B, UP`; ignores `E501`, `B008` (needed for Typer/FastAPI
argument defaults), `C901`.

**Type checking:** mypy configured in `pyproject.toml` — `warn_return_any = true`,
`disallow_untyped_defs = false`, `ignore_missing_imports = true`.

**Tests:** pytest `minversion 8.0`, `testpaths = ["tests"]`, `pythonpath = ["src"]`,
`asyncio_mode = "auto"`. See `TESTING.md`.

**Pre-commit** (`.pre-commit-config.yaml`): standard hygiene hooks plus
`ruff --fix` and `ruff-format`.

**CI** (`.github/workflows/`):
- `publish.yml` — on release: ruff → unit tests → e2e tests → build → PyPI via OIDC Trusted Publishing
- `agent_builder.yml` — issue labeled `agent-build` or a `/build` comment runs `cagent build` and opens a PR; gated on collaborator `admin`/`write` permission

**Deployment:** `Dockerfile` (full, runs `cagent serve`), `Dockerfile.backend`
(slim, runs `uvicorn cagent.main:app`), `frontend/Dockerfile.frontend`,
`docker-compose.yml` (backend + frontend), `render.yaml` (backend web service),
`frontend/vercel.json` (frontend).

**Environment:** `.env.example` documents ~25 variables. Key runtime switches:

- `CAGENT_LEADER_MODEL` / `CAGENT_WORKER_MODEL` — model routing
- `CAGENT_SANDBOX_BACKEND` — `auto` | `docker` | `e2b` | `local`
- `CAGENT_ENABLE_SEMGREP` — opt-in; semgrep is **off by default** (network fetch, >2 min)
- `CAGENT_SEMGREP_TIMEOUT` (120s), `CAGENT_BANDIT_TIMEOUT` (30s)
- `CAGENT_DOCKER_IMAGE` (default `node:20-slim`)
- `CAGENT_CORS_ORIGINS` — **read but never applied**, see `CONCERNS.md`

---

## Version Inconsistencies

Three different versions are claimed for the same package:

- `pyproject.toml` → `2.2.0`
- `src/cagent/__init__.py:10` → `__version__ = "2.0.0"`
- `src/cagent/main.py` FastAPI app + `/health` → `2.1.0`
- `src/cagent/cli.py` build banner → hardcoded `v2.0.0`

---

*Stack analysis: 2026-09-04*

<!-- refreshed: 2026-09-04 -->
