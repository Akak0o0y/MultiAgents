# External Integrations

**Analysis Date:** 2026-09-04

---

## Overview

There is **no database and no persistent datastore**. All state is either
in-process memory, JSON files on disk, or generated source files in a workspace
directory. External surface area is: LLM providers, sandbox execution, benchmark
datasets, and headless browsers.

---

## LLM Providers

All model traffic funnels through one function: `call_agent_llm()` in
`src/cagent/graph/nodes.py:40-139`. It normalizes a model-id prefix into a
`litellm.completion()` kwargs dict. Ten routing branches, checked in order:

| Prefix / match | Env var(s) read | Notes |
| --- | --- | --- |
| `opencode/`, `opencode-headless` | `OPENCODE_API_ENDPOINT`, `OPENCODE_API_KEY` | Rewritten to `openai/<model>` with `api_base`; defaults to `http://localhost:4096/v1` |
| `huggingface` | `HF_ENDPOINT_URL`, `HUGGINGFACE_API_KEY`, `HF_TOKEN` | Local vLLM/TGI/Ollama when `HF_ENDPOINT_URL` is set |
| `openrouter/` | `OPENROUTER_API_KEY` | |
| `anthropic/` or contains `claude` | `ANTHROPIC_API_KEY` | Auto-prefixes `anthropic/` |
| `gemini/` or contains `gemini` | `GEMINI_API_KEY` | Auto-prefixes `gemini/` |
| `openai/`, `gpt-`, `o1`, `o3` | `OPENAI_API_KEY` | Auto-prefixes `openai/` |
| `deepseek/` | `DEEPSEEK_API_KEY` | |
| `mistral/` | `MISTRAL_API_KEY` | |
| `xai/` | `XAI_API_KEY` | |
| `cohere/` | `COHERE_API_KEY` | |

**Failure mode is non-fatal.** Any exception returns a
`# [OpenCode/LLM Synthesis Fallback]` string; `_call_llm()`
(`src/cagent/graph/nodes.py:189`) detects that sentinel and substitutes a
hand-written mock keyed off the system prompt. The pipeline therefore completes
end-to-end with zero API keys configured.

**Default model:** `CAGENT_LEADER_MODEL`, falling back to `gemini/gemini-1.5-flash`.

---

## Live Model-Catalog APIs

`POST /api/models/live` (`src/cagent/main.py:1258-1426`) fans out to five public
endpoints with `httpx`, merges results, then backfills from the static
`MODEL_PRICING_CATALOG`:

| Service | Endpoint | Auth | Timeout |
| --- | --- | --- | --- |
| OpenRouter | `https://openrouter.ai/api/v1/models` | Optional bearer | 4.0s |
| OpenCode | `{OPENCODE_API_ENDPOINT}/models` | Optional bearer | 2.0s |
| OpenAI | `https://api.openai.com/v1/models` | Required, must start `sk-` | 3.0s |
| Google Gemini | `https://generativelanguage.googleapis.com/v1beta/models` | **API key in query string** | 3.0s |
| Hugging Face Hub | `https://huggingface.co/api/models?pipeline_tag=text-generation…` | Optional bearer | 3.0s |

Every call is wrapped in a bare `except Exception: pass` — an unreachable provider
silently contributes nothing.

`GET /api/opencode/status` (`src/cagent/main.py:610`) probes
`{endpoint}/health` with a 0.5s timeout for a connectivity badge.

---

## Sandbox Execution Backends

Selected by `get_execution_sandbox()` (`src/cagent/sandbox/context.py`) from
`CAGENT_SANDBOX_BACKEND` (`auto` | `docker` | `e2b` | `local`); `auto` prefers E2B
when `E2B_API_KEY` is present, else Docker.

**Docker** — `src/cagent/sandbox/docker_runner.py`. `docker.from_env()`, runs
`CAGENT_DOCKER_IMAGE` (default `node:20-slim`) detached with `tail -f /dev/null`,
workspace bind-mounted at `/workspace`, `mem_limit=2g`, `cpu_quota=200000`,
`remove=True`. **If the daemon is unavailable it silently falls back to running
commands as local subprocesses on the host** (`container_id = None`).

**E2B** — `src/cagent/sandbox/e2b_runner.py`. `AsyncSandbox.create()` from
`e2b_code_interpreter`, template `base`. Requires `E2B_API_KEY` or raises.

`docker-compose.yml` mounts `/var/run/docker.sock` into the backend container so
it can spawn sibling containers.

---

## Model Context Protocol (MCP)

`src/cagent/mcp/` implements a JSON-RPC 2.0 client. Protocol version advertised:
`2024-11-05` (`src/cagent/mcp/client.py:88`).

**Transports:** `stdio` (spawns a real subprocess via
`asyncio.create_subprocess_exec`) and `in_memory`/`mock` (handled in-process).

**Three built-in servers** registered by `MCPManager._load_default_servers()`
(`src/cagent/mcp/manager.py:29`), all `in_memory`: `workspace-fs`,
`github-agent`, `claude-mem`. External servers can be added via an
`mcpServers` key in `mcp_config.json`.

**In-process tools** (`src/cagent/mcp/client.py:82-244`):
- `claude-mem` server → `search`, `timeline`, `get_observations` — these return
  **hardcoded placeholder strings**, not real memory queries
- other servers → `view_file` (real), `run_command` (real, `shell=True`, 10s
  timeout), `search_code` (stubbed response)

Exposed over HTTP at `/api/mcp/servers`, `/api/mcp/tools`, `/api/mcp/tools/call`.

---

## Benchmark Data

`src/cagent/benchmarks/swe_runner.py` loads `princeton-nlp/SWE-bench_Lite`
(split `test`) through HuggingFace `datasets.load_dataset`. On any failure it
returns a single hardcoded `astropy__astropy-14182` instance so the runner still
produces output offline.

Predictions stream to JSONL (`predictions.jsonl` by default). Existing repo
artifacts: `demo_predictions.jsonl`, `swe_predictions_test.jsonl`.

---

## Browser Automation

Playwright Chromium, launched with `--no-sandbox --disable-setuid-sandbox
--disable-dev-shm-usage`:

- `src/cagent/sandbox/browser_subagent.py` — `BrowserWebAgent`: navigate (with a
  `localhost` → `127.0.0.1` retry), DOM extraction via `page.evaluate`, click,
  type, screenshot, autonomous goal loop
- `src/cagent/sandbox/visual_verifier.py` — `VisualPlaywrightVerifier`: console-error
  and hydration-mismatch interception, full-page screenshot

Both degrade to error strings if Playwright is not installed.

---

## Persistence (file-based only)

| What | Where | Format |
| --- | --- | --- |
| Episodic memory | `{workspace}/.cagent/memory/episodic_memory.json` | JSON list, capped at 100 entries (`src/cagent/skills/claude_mem.py:54`) |
| Contracts | `{workspace}/contracts/service.d.ts` | TypeScript `.d.ts` |
| Generated code | `{workspace}/src/…`, `{workspace}/tests/test_service.py` | source files |
| DPO/SFT datasets | `./datasets/distillation/cagent_dpo_pairs.jsonl`, `cagent_sft_traces.jsonl` | JSONL |
| Frontend API keys | browser `localStorage` key `cagent_api_keys` | JSON |
| Session/telemetry state | `PROJECT_SESSIONS`, `EVENT_QUEUES`, `SESSIONS` dicts | in-memory, lost on restart |

---

## Auth

**There is none.** No authentication, authorization, session tokens, or rate
limiting on any FastAPI endpoint. CORS is `allow_origins=["*"]`. The only
auth-like code is the `AuthServiceHandler` *sample output* inside
`_mock_worker_code` — generated demo content, not framework auth.

`.github/workflows/agent_builder.yml` is the one place with a real permission
check (`getCollaboratorPermissionLevel`, requires `admin`/`write`).

---

*Integrations analysis: 2026-09-04*

<!-- refreshed: 2026-09-04 -->
