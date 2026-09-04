# Coding Conventions

**Last updated:** 2026-09-04

How code in this repository is written. Read this before your first change.

---

## Enforced style

Ruff is the authority, configured in `pyproject.toml`:

- `line-length = 100`, `target-version = "py310"`
- Rules: `E`, `W` (pycodestyle), `F` (pyflakes), `I` (isort), `C4`
  (comprehensions), `B` (bugbear), `UP` (pyupgrade)
- Ignored: `E501` — the formatter handles line length; `B008` — required, since
  Typer and FastAPI both put function calls in argument defaults; `C901` —
  complexity

Run before committing:

```bash
ruff check src/ tests/
ruff format --check src/ tests/
```

`.pre-commit-config.yaml` wires `ruff --fix` and `ruff-format` into a commit
hook alongside trailing-whitespace, end-of-file, and YAML/TOML/JSON checks.
Releases are gated on `ruff check src tests` in CI.

The codebase predates parts of its own `UP` ruleset — `typing.Dict`,
`typing.List`, and `typing.Optional` are used throughout rather than the PEP
585/604 builtins. Match surrounding code rather than modernizing in passing.

---

## Naming

| Kind | Convention | Examples |
| --- | --- | --- |
| Modules | `snake_case` | `event_stream.py`, `docker_runner.py` |
| Functions | `snake_case` | `calculate_sha256`, `run_security_scan` |
| Graph nodes | `snake_case` + `_node` | `worker_node`, `verifier_node` |
| Private helpers | leading underscore | `_call_llm`, `_parse_error_location` |
| Classes | `PascalCase` + role suffix | `DockerSandboxManager`, `MCTSBranchingEngine`, `ECCSkill` |
| Constants | `SCREAMING_SNAKE` | `MODEL_PRICING_CATALOG`, `CODE_FENCE_PATTERN` |
| Enums | `PascalCase` class, `SCREAMING_SNAKE` members | `ComplexityTier.TIER_1_FLASH` |
| React components | `PascalCase` file and function | `AmbientOrbs.tsx` |
| React hooks | `use` prefix, `camelCase` | `usePipelineStream.ts` |

---

## Typing

Type hints are used broadly but not enforced — mypy runs with
`disallow_untyped_defs = false` and is absent from CI. Return annotations are
near-universal, including explicit `-> None` on procedures.

Data shapes are Pydantic v2 `BaseModel` with `Field(description=…)` on nearly
every attribute, and `default_factory` for mutable defaults. Two deliberate
exceptions:

- `ProjectState` is a `TypedDict` (`graph/state.py:82`) because LangGraph
  requires a plain mapping for its state channel
- `SpeculativeBranch` is a `@dataclass` (`graph/mcts_engine.py:14`)

Serialize with `model_dump()`. For anything crossing the SSE boundary, use
`_serialize_state_element()` (`main.py:202`), which recursively converts Pydantic
models, enums, and containers to JSON-safe values.

---

## Error handling

The codebase uses three distinct dialects. The differences are deliberate in one
case and historical in the others, so choose consciously.

### 1. Silent degradation — for optional subsystems

Roughly 40 occurrences of `except Exception: pass`. Appropriate when a feature is
genuinely optional and absence is a supported state:

```python
try:
    import docker
    self._docker_client = docker.from_env()
    ...
except Exception:
    # Fallback to local workspace subprocess if docker daemon unavailable
    self.container_id = None
```

### 2. Sentinel strings — for model calls

LLM failures never raise. `call_agent_llm` returns a marker string, and
`_call_llm` matches on that prefix to substitute a deterministic mock:

```python
except Exception as e:
    return f"# [OpenCode/LLM Synthesis Fallback]\n# Target: {model_id}\n# Info: {str(e)}\n"
```

This is what makes the pipeline runnable with no API keys.

### 3. Explicit warnings — for anything that decides correctness

**This is the standard to follow.** Added when a class of silent-failure defects
was fixed. `report_scanner_incomplete()` (`graph/verifier.py:39`) raises a
`RuntimeWarning` so a security gate that never ran can never be mistaken for a
clean pass — and it catches *named* exception types rather than bare `Exception`:

```python
except FileNotFoundError:
    report_scanner_incomplete("semgrep", "interpreter or executable not found")
except subprocess.TimeoutExpired:
    report_scanner_incomplete("semgrep", "timed out; raise CAGENT_SEMGREP_TIMEOUT")
except json.JSONDecodeError as exc:
    report_scanner_incomplete("semgrep", f"unparsable JSON output: {exc}")
```

Note the separation it encodes: an unavailable scanner is a **coverage gap**, not
a finding. It warns, and leaves the findings list empty.

`run_deterministic_checks` (same file, lines 199-259) still uses dialect 1 for
its compiler phases and should be migrated — see [concerns.md](concerns.md)
item 7.

In FastAPI handlers, use `HTTPException` for genuine client errors (404 for an
unknown thread, 500 for an unreadable file).

---

## Subprocess calls

Every `subprocess.run` in the codebase passes the same defensive set. Match it:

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

Use `sys.executable`, never a bare `python` — `verifier.py:346` builds
`py_exe = f'"{sys.executable}"'` so the running interpreter's environment is
honored. To locate a console script, use `find_scanner_executable()`
(`verifier.py:17`), which checks the interpreter's own scripts directory before
falling back to `shutil.which`; this makes scanners resolvable even when the
virtualenv is not on `PATH`.

Timeouts are always explicit, and env-tunable where the cost is variable:
verification 60s, bandit 30s, semgrep 120s, MCP `run_command` 10s.

---

## Filesystem

`pathlib.Path` throughout; `os.path` is not used for path construction. Writes
create parents first and pin the encoding:

```python
dest.parent.mkdir(parents=True, exist_ok=True)
with open(dest, "w", encoding="utf-8") as f:
    f.write(code_content)
```

Reads that may encounter generated or foreign content use
`encoding="utf-8", errors="replace"`.

---

## Async

The sandbox, MCP, browser, and subagent layers are async; the graph pipeline is
synchronous. Bridge at the edges — `asyncio.run()` inside Typer commands
(`cli.py:358`, `cli.py:395`), and FastAPI's native async handlers on the server.

Where both pipeline shapes are possible, detect rather than assume:

```python
if hasattr(pipeline, "astream"):
    async for chunk in pipeline.astream(state, config=config): ...
else:
    for chunk in pipeline.stream(state, config=config): ...
```

---

## Documentation in code

Every module opens with a one-line docstring; every public function and class has
one. Long files use section banners:

```python
# ------------------ Lifecycle Hooks ------------------
```

Comments explain *why*, not *what*. The best examples in the codebase record a
defect so it is not reintroduced — follow this when fixing a bug:

```python
# Each target file gets its own generation pass. Reusing a single response for
# every path wrote byte-identical files, so the contract slice is re-sent per
# file instead, keeping worker context linear in the size of one file.
```

---

## Frontend

`"use client"` on every interactive file. The theme is a two-value union
(`"vs-dark" | "claude-light"`) with a derived `isDark` boolean, applied through
inline ternaries on Tailwind class strings rather than CSS variables:

```tsx
className={`... ${isDark ? "bg-[#252526] border-[#333333]" : "bg-white border-[#E8E2D8]"}`}
```

State is all `useState` in a single component — no reducer, context, or store.
Guard hydration with a `mounted` flag plus `suppressHydrationWarning` on
time-dependent nodes.

Two things to fix rather than imitate: API base URLs are hardcoded at each call
site and inconsistent between `http://localhost:8000` and `http://127.0.0.1:8000`;
and new UI should be extracted into `frontend/components/` rather than added to
the 3,219-line `page.tsx`.

---

## The four invariants

Beyond style, `CONTRIBUTING.md` requires every change to preserve the
architectural invariants — contracts as the only inter-agent channel, native
token-free verification, linear context, and no placeholders. See
[architecture.md](architecture.md).
