# External Integrations

**Last updated:** 2026-09-04

Everything the framework talks to, and where state is kept.

There is **no database and no persistent datastore**. All state lives in process
memory, JSON files, or generated source in a workspace directory. There is also
**no authentication** on any endpoint — see [concerns.md](concerns.md).

---

## LLM providers

All model traffic goes through one function: `call_agent_llm()`
(`graph/nodes.py:40-139`). It maps a model-id prefix onto `litellm.completion()`
arguments. Ten branches, checked in order:

| Model id pattern | Environment variables | Notes |
| --- | --- | --- |
| `opencode/…`, `opencode-headless` | `OPENCODE_API_ENDPOINT`, `OPENCODE_API_KEY` | Rewritten to `openai/<model>` with an `api_base`; defaults to `http://localhost:4096/v1` |
| contains `huggingface` | `HF_ENDPOINT_URL`, `HUGGINGFACE_API_KEY`, `HF_TOKEN` | Targets a local vLLM/TGI/Ollama server when `HF_ENDPOINT_URL` is set |
| `openrouter/…` | `OPENROUTER_API_KEY` | |
| `anthropic/…` or contains `claude` | `ANTHROPIC_API_KEY` | Prefix added automatically |
| `gemini/…` or contains `gemini` | `GEMINI_API_KEY` | Prefix added automatically |
| `openai/…`, `gpt-…`, `o1…`, `o3…` | `OPENAI_API_KEY` | Prefix added automatically |
| `deepseek/…` | `DEEPSEEK_API_KEY` | |
| `mistral/…` | `MISTRAL_API_KEY` | |
| `xai/…` | `XAI_API_KEY` | |
| `cohere/…` | `COHERE_API_KEY` | |

**To add a provider**, add a branch to `call_agent_llm` following the existing
shape, then add entries to both `MODEL_PRICING_CATALOG` (`main.py`) and
`MODEL_SPECS` (`frontend/app/page.tsx`) — these two catalogs are maintained by
hand and will otherwise drift.

### Failures never raise

Any exception returns a `# [OpenCode/LLM Synthesis Fallback]` marker string.
`_call_llm()` (`graph/nodes.py:189`) detects that prefix and substitutes a
deterministic built-in response chosen by inspecting the system prompt —
contract, decomposition, or worker code.

This is why the CLI, the pipeline, and the entire test suite work with **zero API
keys configured**. It also means a misconfigured key produces plausible mock
output rather than an error, so check logs when results look generic.

Default model: `CAGENT_LEADER_MODEL`, falling back to `gemini/gemini-1.5-flash`.

---

## Live model catalogs

`POST /api/models/live` (`main.py:1258-1426`) queries five public endpoints with
`httpx`, merges the results, and backfills anything missing from the static
catalog:

| Service | Endpoint | Auth | Timeout |
| --- | --- | --- | --- |
| OpenRouter | `openrouter.ai/api/v1/models` | Optional bearer | 4.0s |
| OpenCode | `{OPENCODE_API_ENDPOINT}/models` | Optional bearer | 2.0s |
| OpenAI | `api.openai.com/v1/models` | Required, must begin `sk-` | 3.0s |
| Google Gemini | `generativelanguage.googleapis.com/v1beta/models` | Key in query string | 3.0s |
| Hugging Face Hub | `huggingface.co/api/models?pipeline_tag=text-generation…` | Optional bearer | 3.0s |

Each call is individually wrapped in `except Exception: pass`, so an unreachable
provider silently contributes nothing. There is no caching — the dashboard calls
this on mount and again on every key save.

`GET /api/opencode/status` probes `{endpoint}/health` with a 0.5s timeout to
drive a connectivity badge.

---

## Sandboxes

`get_execution_sandbox()` (`sandbox/context.py`) picks a backend from
`CAGENT_SANDBOX_BACKEND` — `auto`, `docker`, `e2b`, or `local`. Under `auto`,
E2B wins if `E2B_API_KEY` is set, otherwise Docker.

**Docker** (`sandbox/docker_runner.py`) runs `CAGENT_DOCKER_IMAGE` (default
`node:20-slim`) detached with `tail -f /dev/null`, binds the workspace at
`/workspace`, and caps resources at `mem_limit=2g`, `cpu_quota=200000`, with
`remove=True`.

> **Important:** if the Docker daemon is unavailable, initialization catches the
> error and sets `container_id = None`, after which commands run as **local
> subprocesses on the host**. Callers asking for isolation get none, with no
> signal. See [concerns.md](concerns.md) item 4.

**E2B** (`sandbox/e2b_runner.py`) creates an `AsyncSandbox` from
`e2b_code_interpreter` using template `base`. Raises without `E2B_API_KEY`.

`docker-compose.yml` mounts `/var/run/docker.sock` into the backend container so
it can start sibling containers.

---

## Model Context Protocol

`src/cagent/mcp/` implements a JSON-RPC 2.0 client advertising protocol version
`2024-11-05`.

**Transports:** `stdio`, which spawns a real subprocess via
`asyncio.create_subprocess_exec`, and `in_memory`/`mock`, handled in-process.

**Built-in servers** registered by `MCPManager._load_default_servers()` — all
`in_memory`: `workspace-fs`, `github-agent`, `claude-mem`. External servers can
be declared under an `mcpServers` key in `mcp_config.json`.

**In-process tools** (`mcp/client.py:82-244`):

| Server | Tool | Behavior |
| --- | --- | --- |
| default | `view_file` | Real — reads the path from disk |
| default | `run_command` | Real — `subprocess.run(shell=True)`, 10s timeout |
| default | `search_code` | Stubbed response |
| `claude-mem` | `search`, `timeline`, `get_observations` | **Hardcoded placeholder strings**, not real memory queries |

The `claude-mem` tools are surfaced in the dashboard as though they query a live
memory database. Real memory lives in `skills/claude_mem.py` and is not connected
to them — see [concerns.md](concerns.md) item 16.

Exposed over HTTP at `/api/mcp/servers`, `/api/mcp/tools`, and
`/api/mcp/tools/call`.

---

## Benchmark data

`benchmarks/swe_runner.py` loads `princeton-nlp/SWE-bench_Lite` (split `test`)
through HuggingFace `datasets`. On any failure it falls back to a single
hardcoded `astropy__astropy-14182` instance, so the runner still produces output
offline.

Predictions stream to JSONL — `predictions.jsonl` by default. The repository
already contains `demo_predictions.jsonl` and `swe_predictions_test.jsonl`.

---

## Browser automation

Playwright Chromium, launched with `--no-sandbox --disable-setuid-sandbox
--disable-dev-shm-usage`:

- **`BrowserWebAgent`** (`sandbox/browser_subagent.py`) — navigation with a
  `localhost` → `127.0.0.1` retry, DOM extraction via `page.evaluate`, click,
  type, screenshot, and an autonomous goal loop
- **`VisualPlaywrightVerifier`** (`sandbox/visual_verifier.py`) — intercepts
  console errors and hydration mismatches, captures a full-page screenshot

Both return error strings rather than raising when Playwright is not installed.

---

## Where state is persisted

| What | Location | Format |
| --- | --- | --- |
| Episodic memory | `{workspace}/.cagent/memory/episodic_memory.json` | JSON list, capped at 100 entries |
| Contracts | `{workspace}/contracts/service.d.ts` | TypeScript declarations |
| Generated code | `{workspace}/src/…`, `{workspace}/tests/test_service.py` | Source files |
| DPO / SFT datasets | `./datasets/distillation/*.jsonl` | JSONL |
| Dashboard API keys | Browser `localStorage`, key `cagent_api_keys` | JSON |
| Sessions and telemetry | `PROJECT_SESSIONS`, `EVENT_QUEUES`, `SESSIONS` | In-memory — lost on restart |

---

## Authentication

None. No auth, authorization, session tokens, or rate limiting on any FastAPI
endpoint, and CORS is `allow_origins=["*"]`. The `AuthServiceHandler` visible in
the codebase is *sample generated output* inside the offline mocks, not framework
auth.

The one real permission check is in `.github/workflows/agent_builder.yml`, which
verifies the triggering user holds `admin` or `write` before running a build.

Read [concerns.md](concerns.md) items 1–5 before exposing the server beyond
localhost.
