# Technology Stack

**Last updated:** 2026-09-04

What the project is built on, and what each dependency is actually used for.

---

## Two halves

| Half | Language | Entry point | Default port |
| --- | --- | --- | --- |
| Backend / framework | Python ≥ 3.10 | `src/cagent/cli.py`, `src/cagent/main.py` | 8000 |
| Dashboard | TypeScript / React | `frontend/app/page.tsx` | 3000 |

They are independently installable and communicate over HTTP and Server-Sent
Events. Neither requires the other to run.

---

## Backend

**Runtime.** Python `>=3.10` (`pyproject.toml`); classifiers cover 3.10 through
3.12. Docker images pin `python:3.11-slim`; `render.yaml` pins `3.10.0`.

**Build.** `hatchling`. The wheel packages `src/cagent` only. Console script:
`cagent = "cagent.cli:cli"`.

### Dependencies and what uses them

| Package | Used for |
| --- | --- |
| `typer[all]` | The CLI and its six sub-apps — `src/cagent/cli.py` |
| `rich` | All terminal output: panels, tables, progress spinners |
| `langgraph` | The `StateGraph` pipeline — **optional at runtime** |
| `langchain-core` | Transitive support for langgraph |
| `litellm` | The universal provider router — **optional at runtime** |
| `pydantic` | Every model in `graph/state.py`, `mcp/protocol.py`, `sandbox/base.py` |
| `fastapi` | The telemetry and studio server, `src/cagent/main.py` |
| `uvicorn[standard]` | ASGI server behind `cagent serve` |
| `e2b-code-interpreter` | Cloud sandbox, `sandbox/e2b_runner.py` |
| `datasets` | SWE-bench loading, `benchmarks/swe_runner.py` |
| `docker` | Local sandbox, `sandbox/docker_runner.py` |
| `sse-starlette` | `EventSourceResponse` — **optional**, guarded by a flag |
| `numpy` | Declared, but no import exists in `src/cagent/` |
| `python-dotenv` | Declared, but environment is read through `os.getenv` directly |
| `gitpython` | Declared, but git is invoked through `subprocess` instead |

**Optional extras:**

- `enterprise` — `semgrep`, `bandit`, `pygls`, `playwright`
- `dev` — the enterprise set plus `pytest`, `pytest-asyncio`, `pytest-cov`,
  `ruff`, `mypy`, `pre-commit`, `httpx`

### Graceful degradation

Several nominally-required dependencies are wrapped in `try/except ImportError`,
and the system runs without them. This is deliberate — it is what lets the whole
test suite pass with no API keys and no Docker daemon:

| Missing | Fallback |
| --- | --- |
| `langgraph` | `FallbackContractPipeline`, a hand-rolled state machine (`graph/pipeline.py:56`) |
| `litellm` | Deterministic built-in mock responses (`graph/nodes.py:12`) |
| `sse_starlette` | Raw `StreamingResponse` with manual SSE framing (`main.py:15`) |
| `pygls` / `lsprotocol` | LSP disabled with a printed message (`lsp_server.py:8`) |
| `playwright` | Browser and vision features return error strings |
| Docker daemon | Commands run as local subprocesses — see [concerns.md](concerns.md) item 4 |

---

## Frontend

**Framework.** Next.js `14.2.4` (App Router), React `18.3.1`, TypeScript `5.4.5`.
`next.config.js` sets `reactStrictMode: true` and `output: "standalone"`.

| Package | Used for |
| --- | --- |
| `@monaco-editor/react` | The code editor tab; loaded via `next/dynamic` with `ssr: false` |
| `framer-motion` | Tab transitions, agent cards, `AnimatedBeam.tsx` |
| `lucide-react` | All iconography — about 25 icons imported in `page.tsx` |
| `tailwindcss` | Styling, with `darkMode: "class"` |
| `clsx`, `tailwind-merge` | Declared but not imported by current source |

**TypeScript config.** `strict: true`, `target: es5`,
`moduleResolution: "bundler"`, path alias `@/*` → `./*`.

**Theme.** `tailwind.config.js` defines two named palettes the UI toggles
between — `vs.*` (VS Code dark) and `claude.*` (warm ivory) — plus four custom
keyframe animations (`orbFloat1` through `orbFloat3`, `beamPulse`).

---

## Tooling

**Ruff** is the single style authority: `line-length = 100`,
`target-version = "py310"`, rules `E, W, F, I, C4, B, UP`. It ignores `E501`
(the formatter handles length), `B008` (Typer and FastAPI both require function
calls in argument defaults), and `C901`. See [conventions.md](conventions.md).

**mypy** is configured (`warn_return_any = true`,
`disallow_untyped_defs = false`, `ignore_missing_imports = true`) but is not
wired into CI or pre-commit.

**pytest**: `minversion 8.0`, `testpaths = ["tests"]`, `pythonpath = ["src"]`,
`asyncio_mode = "auto"`. See [testing.md](testing.md).

**pre-commit** (`.pre-commit-config.yaml`) runs trailing-whitespace,
end-of-file, YAML/TOML/JSON checks, then `ruff --fix` and `ruff-format`.

---

## CI and deployment

`.github/workflows/publish.yml` — on release or manual dispatch: ruff → unit
tests → e2e tests → build → publish to PyPI via OIDC Trusted Publishing.
Note that this **does not run on push or pull request**.

`.github/workflows/agent_builder.yml` — an issue labeled `agent-build`, or a
comment starting with `/build`, runs `cagent build` against the issue text and
opens a pull request. Gated on the sender holding `admin` or `write` permission.

| Target | File |
| --- | --- |
| Full image (`cagent serve`) | `Dockerfile` |
| Slim backend (uvicorn) | `Dockerfile.backend` |
| Dashboard | `frontend/Dockerfile.frontend` |
| Local stack | `docker-compose.yml` |
| Render | `render.yaml` |
| Vercel | `frontend/vercel.json` |

---

## Environment variables

`.env.example` documents around 25. The ones that change behavior:

| Variable | Effect |
| --- | --- |
| `CAGENT_LEADER_MODEL` | Model used by the leader and refactor agents. Defaults to `gemini/gemini-1.5-flash` |
| `CAGENT_WORKER_MODEL` | Model used by workers |
| `CAGENT_SANDBOX_BACKEND` | `auto` \| `docker` \| `e2b` \| `local` |
| `CAGENT_DOCKER_IMAGE` | Sandbox image; defaults to `node:20-slim` |
| `CAGENT_ENABLE_SEMGREP` | Opt-in. Semgrep is **off by default** because its ruleset is fetched over the network and routinely exceeds two minutes |
| `CAGENT_SEMGREP_TIMEOUT` | Seconds; default 120 |
| `CAGENT_BANDIT_TIMEOUT` | Seconds; default 30 |
| `CAGENT_CORS_ORIGINS` | **Read but never applied** — see [concerns.md](concerns.md) item 8 |

Provider keys are listed in [integrations.md](integrations.md).

---

## Version numbers disagree

Four files claim different versions for the same package. Worth reconciling
before the next release:

| Source | Version |
| --- | --- |
| `pyproject.toml` | `2.2.0` |
| `src/cagent/__init__.py` | `2.0.0` |
| `src/cagent/main.py` (app metadata and `/health`) | `2.1.0` |
| `src/cagent/cli.py` (build banner) | `2.0.0` |
