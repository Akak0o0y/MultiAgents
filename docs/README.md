# MultiAgents Documentation

**Last updated:** 2026-09-04

`contract-agent` (CLI: `cagent`) is a contract-driven multi-agent framework for
autonomous software engineering. A Leader agent synthesizes an immutable,
SHA-256-signed TypeScript contract; worker agents implement slices of it without
sharing conversational history; and correctness is decided by native compilers and
test runners rather than by asking a model whether the code is right.

These documents describe the framework itself — not the code it generates.

---

## Start here

| If you are… | Read, in order |
| --- | --- |
| New to the project | [Architecture](architecture.md) → [Structure](structure.md) → [Stack](stack.md) |
| About to change code | [Conventions](conventions.md) → [Testing](testing.md) → [Concerns](concerns.md) |
| Adding a model provider or sandbox | [Integrations](integrations.md) → [Stack](stack.md) |
| Assessing risk before deploying | [Concerns](concerns.md) — items 1–5 are security |

---

## The documents

**[architecture.md](architecture.md)** — How the system works. The hub-and-spoke
pattern and the four invariants behind it, the eight-node pipeline and its
circuit breaker, how state flows, the key abstractions, and every entry point.
Start here.

**[structure.md](structure.md)** — Where everything lives. Which directories are
source and which are generated output, an annotated file tree, and a "to change
X, go to Y" lookup table.

**[stack.md](stack.md)** — What it is built on. Languages, dependencies and what
each is actually used for, tooling and CI, environment variables, and the
graceful-degradation pattern that lets most dependencies be absent at runtime.

**[conventions.md](conventions.md)** — How code here is written. Enforced style,
naming, typing, filesystem and subprocess patterns, and the three distinct
error-handling dialects in the codebase — including which one to follow.

**[testing.md](testing.md)** — How correctness is checked. Framework setup,
what each test file covers, the regression-suite pattern worth copying, the
near-absence of mocking and why that works here, and the known gaps.

**[integrations.md](integrations.md)** — What it talks to. Ten LLM provider
routes, five live catalog APIs, the Docker and E2B sandboxes, MCP, benchmark
data, browser automation, and where state is persisted. There is no database and
no authentication.

**[concerns.md](concerns.md)** — What is wrong with it. Twenty-two findings
ordered by severity, each with a file and line: security, correctness,
duplication, performance, testing gaps, and repository hygiene. Ends with the
parts that are genuinely well built and should be used as the standard when
fixing the rest.

---

## Orientation facts

A few things that are easy to get wrong when first reading this repository:

- **It is smaller than it looks.** A naive source-file count returns ~11,449
  Python/TypeScript files; 11,345 of those are in `.venv/`. Real first-party
  source is roughly 75 files and 14,000 lines.
- **Every `workspace*` directory is generated output, not source.** They are
  products of running the tool. `workspace/src/` currently holds a generated
  chess application. Do not read, lint, or refactor them as if they were the
  codebase. See [structure.md](structure.md).
- **The pipeline is implemented twice.** LangGraph is optional; when it is
  absent a hand-rolled state machine takes over. Changes to node order or routing
  must be made in both. See [architecture.md](architecture.md).
- **It runs with zero API keys.** Model failures fall back to deterministic
  built-in responses, which is why the whole test suite passes offline. See
  [integrations.md](integrations.md).

---

## Running it

```bash
pip install -e ".[dev]"
cagent build "Implement Stripe webhook verification" --workspace ./my_project
cagent verify --workspace ./my_project --compiler pytest
cagent serve                      # FastAPI + SSE telemetry on :8000
cd frontend && npm install && npm run dev    # dashboard on :3000
```

Tests:

```bash
pytest tests/unit -v
pytest tests/e2e -v
```

Both suites were green at the time of writing — 57 unit tests, 6 e2e.
See [testing.md](testing.md) for the Windows invocation and current coverage.

---

## Related material

- [`CONTRIBUTING.md`](../CONTRIBUTING.md) — the four architectural invariants any
  change must preserve, plus local setup and PR flow
- [`.planning/codebase/`](../.planning/codebase/) — the same analysis in the
  format GSD planning workflows consume. It covers the same ground as this
  folder; if you update one, update the other.
- [`paper/`](../paper/) — the research manuscript behind the design
