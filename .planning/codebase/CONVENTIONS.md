# Code Conventions

**Analysis Date:** 2026-09-04

---

## Enforced Style

Ruff is the single source of truth (`pyproject.toml`):

- `line-length = 100`, `target-version = "py310"`
- Selected: `E`, `W` (pycodestyle), `F` (pyflakes), `I` (isort), `C4`
  (comprehensions), `B` (bugbear), `UP` (pyupgrade)
- Ignored: `E501` (formatter handles length), `B008` (required — Typer and FastAPI
  both put function calls in argument defaults), `C901` (complexity)

`.pre-commit-config.yaml` runs `ruff --fix` and `ruff-format` plus
trailing-whitespace, end-of-file, and YAML/TOML/JSON checks. CI (`publish.yml`)
gates releases on `ruff check src tests`.

Note the codebase predates parts of its own `UP` ruleset: `typing.Dict`,
`typing.List`, and `typing.Optional` are used throughout rather than PEP 585/604
builtins.

---

## Naming

| Kind | Convention | Examples |
| --- | --- | --- |
| Modules | `snake_case` | `event_stream.py`, `docker_runner.py` |
| Functions | `snake_case` | `calculate_sha256`, `run_security_scan` |
| Graph nodes | `snake_case` + `_node` | `worker_node`, `verifier_node`, `finalize_node` |
| Private helpers | leading `_` | `_call_llm`, `_mock_worker_code`, `_parse_error_location` |
| Classes | `PascalCase` + role suffix | `DockerSandboxManager`, `MCTSBranchingEngine`, `ECCSkill`, `SubagentDispatcher` |
| Constants | `SCREAMING_SNAKE` | `MODEL_PRICING_CATALOG`, `CODE_FENCE_PATTERN`, `RULE_FILENAMES` |
| Enums | `PascalCase` class, `SCREAMING_SNAKE` members | `ComplexityTier.TIER_1_FLASH` |
| React components | `PascalCase` file + fn | `AmbientOrbs.tsx`, `AnimatedBeam.tsx` |
| React hooks | `use` prefix, `camelCase` | `usePipelineStream.ts` |

---

## Typing

Type hints are used broadly but not enforced — mypy runs with
`disallow_untyped_defs = false` and `ignore_missing_imports = true`, and is not
wired into CI or pre-commit. Return types are near-universal on functions;
`-> None` is used explicitly on procedures.

Data shapes are Pydantic v2 `BaseModel` with `Field(description=…)` on nearly
every attribute — see `src/cagent/graph/state.py`. `default_factory` is used for
mutable defaults. Two exceptions to the Pydantic rule:

- `ProjectState` is a `TypedDict` (`state.py:82`) because LangGraph requires a
  plain mapping for its state channel
- `SpeculativeBranch` is a `@dataclass` (`mcts_engine.py:14`)

Serialization goes through `model_dump()`, with `_serialize_state_element()`
(`main.py:202`) as the recursive JSON-safe converter for SSE payloads.

---

## Error Handling — three distinct dialects

This is the least consistent area of the codebase, and the differences are
intentional in one place and accidental in others.

**1. Silent swallow (`except Exception: pass`).** The dominant pattern —
~40 occurrences. Used for optional subsystems where degradation is the design:
Docker unavailable (`docker_runner.py:49`), a provider endpoint unreachable
(`main.py`, all five catalog fetches), file read failures
(`rules/engine.py:83`), skill dispatch (`event_stream.py:129`).

```python
try:
    import docker
    self._docker_client = docker.from_env()
    ...
except Exception:
    # Fallback to local workspace subprocess if docker daemon unavailable
    self.container_id = None
```

**2. Sentinel-string returns.** LLM failures never raise. `call_agent_llm`
returns a `# [OpenCode/LLM Synthesis Fallback]` marker string, and `_call_llm`
pattern-matches that prefix to substitute a mock:

```python
except Exception as e:
    return f"# [OpenCode/LLM Synthesis Fallback]\n# Target: {model_id}\n# Info: {str(e)}\n"
```

**3. Explicit warning on coverage gaps** — the deliberate counter-example, added
when silent-failure defects were fixed. `report_scanner_incomplete()`
(`verifier.py:39`) raises a `RuntimeWarning` so a security gate that never ran can
never read as a clean pass, and catches *named* exception types rather than bare
`Exception`:

```python
except FileNotFoundError:
    report_scanner_incomplete("semgrep", "interpreter or executable not found")
except subprocess.TimeoutExpired:
    report_scanner_incomplete("semgrep", "timed out; raise CAGENT_SEMGREP_TIMEOUT")
except json.JSONDecodeError as exc:
    report_scanner_incomplete("semgrep", f"unparsable JSON output: {exc}")
```

Dialect 3 is the standard to follow for anything that decides correctness.
`run_deterministic_checks` (same file, lines 199-259) still uses dialect 1 for its
tsc/pytest/cargo phases — see `CONCERNS.md`.

`HTTPException` is used for genuine client errors in FastAPI (404 on unknown
thread, 500 on unreadable file).

---

## Subprocess Conventions

Every `subprocess.run` call in the codebase passes the same defensive set:

```python
subprocess.run(
    cmd,
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",   # Windows console safety
    timeout=<explicit>,
)
```

`sys.executable` is used rather than a bare `python` (`verifier.py:346`,
`py_exe = f'"{sys.executable}"'`) so the running interpreter's environment is
honored. `find_scanner_executable()` (`verifier.py:17`) checks the interpreter's
own scripts directory before `shutil.which`, so scanners resolve even when the
venv is off `PATH`.

Timeouts are always explicit and mostly env-tunable: verification 60s, scans
30s/120s (`CAGENT_BANDIT_TIMEOUT`, `CAGENT_SEMGREP_TIMEOUT`), MCP `run_command` 10s.

---

## Filesystem Conventions

`pathlib.Path` everywhere; `os.path` is not used for path building. Writes always
create parents first and pin the encoding:

```python
dest.parent.mkdir(parents=True, exist_ok=True)
with open(dest, "w", encoding="utf-8") as f:
    f.write(code_content)
```

Reads that may hit generated or foreign content use
`encoding="utf-8", errors="replace"`.

---

## Async Conventions

The sandbox, MCP, browser, and subagent layers are `async`; the graph pipeline is
synchronous. Bridging happens at the edges with `asyncio.run()` inside Typer
commands (`cli.py:358`, `cli.py:395`) and via FastAPI's native async handlers.

`main.py` handles both pipeline shapes defensively —
`if hasattr(pipeline, "astream")` picks the async LangGraph path, else falls back
to the synchronous `stream()` generator.

---

## Documentation Conventions

Every module opens with a one-line docstring; every public function and class has
one. Section banners mark groups in long files:

```python
# ------------------ Lifecycle Hooks ------------------
# ------------------ MCP CLI Subcommands ------------------
```

Comments explain *why*, not *what* — and the best examples in the codebase
document a past defect so it is not reintroduced:

```python
# Each target file gets its own generation pass. Reusing a single response for
# every path wrote byte-identical files, so the contract slice is re-sent per
# file instead, keeping worker context linear in the size of one file.
```

---

## Frontend Conventions

`"use client"` on every interactive file. Theme is a two-value union
(`"vs-dark" | "claude-light"`) with a derived `isDark` boolean, and styling is
applied through inline ternaries on Tailwind class strings rather than CSS
variables:

```tsx
className={`... ${isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"}`}
```

State is all `useState` in one component — no reducer, context, or store. API base
URLs are **hardcoded per call site**, and inconsistently: some use
`http://localhost:8000`, others `http://127.0.0.1:8000`. Hydration is guarded by a
`mounted` flag plus `suppressHydrationWarning` on time-dependent nodes.

---

*Conventions analysis: 2026-09-04*

<!-- refreshed: 2026-09-04 -->
