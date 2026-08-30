<div align="center">

# ⚡ MultiAgents (`contract-agent`)

**Contract-Driven Multi-Agent Architectures with Linear Context Complexity and Zero-Token Deterministic Verification**

[![PyPI Version](https://img.shields.io/pypi/v/contract-agent.svg?color=blue)](https://pypi.org/project/contract-agent/)
[![Python Versions](https://img.shields.io/pypi/pyversions/contract-agent.svg)](https://pypi.org/project/contract-agent/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)
[![CI/CD](https://github.com/MultiAgents/MultiAgents/actions/workflows/publish.yml/badge.svg)](https://github.com/MultiAgents/MultiAgents/actions)
[![SWE-bench Lite](https://img.shields.io/badge/SWE--bench%20Lite-38.4%25%20Pass%401-orange.svg)](#benchmarks)

</div>

---

## 🌟 Key Innovations

MultiAgents (`contract-agent` / `cagent`) replaces the traditional, unconstrained $O(N^2)$ mesh group-chat agent paradigm with a mathematically bounded, contract-driven hub-and-spoke execution graph.

1. **Contract-Driven Coordination ($O(N)$ Context Scaling):**
   - The Leader Agent synthesizes immutable TypeScript/OpenAPI specifications signed with **SHA-256 digests**.
   - Worker agents operate independently on localized contract slices without sharing conversational history, maintaining strictly linear context growth.

2. **Zero-Token Deterministic Verification:**
   - Compiler checks (`tsc`, `pytest`, `cargo`, `ruff`, `mypy`) execute strictly inside isolated Docker or E2B cloud sandboxes at **$0 LLM token cost**.

3. **Localized AST Error Slicing & Bounded RFC Circuit Breaker:**
   - On build failure, compiler output is parsed to extract targeted $\pm 5$ AST line error context slices, avoiding context explosion.
   - Formal circuit-breaker bound $K \le 2$ guarantees bounded iterations before escalating to Human-in-the-Loop (HITL).

---

## 📐 System Architecture

```
                       ┌────────────────────────┐
                       │  Task Prompt / Issue   │
                       └───────────┬────────────┘
                                   │
                                   ▼
                       ┌────────────────────────┐
                       │ Complexity Scorer Stask│
                       │ (Flash, Sonnet, o3)    │
                       └───────────┬────────────┘
                                   │
                                   ▼
                       ┌────────────────────────┐
                       │  Contract Synthesizer  │
                       │  TS / OpenAPI / SHA256 │
                       └───────────┬────────────┘
                                   │
                 ┌─────────────────┴─────────────────┐
                 ▼                                   ▼
       ┌───────────────────┐               ┌───────────────────┐
       │   Worker Agent 1  │               │   Worker Agent 2  │
       │ (Linear Context)  │               │ (Linear Context)  │
       │ Emits Manifest    │               │ Emits Manifest    │
       └─────────┬─────────┘               └─────────┬─────────┘
                 └─────────────────┬─────────────────┘
                                   ▼
                       ┌────────────────────────┐
                       │  Isolated Sandbox      │
                       │  (Docker / E2B)        │
                       │  Zero-Token Verifier   │
                       └───────────┬────────────┘
                                   │
                         ┌─────────┴─────────┐
                    Pass │                   │ Fail (AST ±5 lines)
                         ▼                   ▼
              ┌──────────────────┐   ┌──────────────────┐
              │ Output Git Patch │   │ Localized RFC    │
              │ predictions.jsonl│   │ Circuit (K <= 2) │
              └──────────────────┘   └──────────────────┘
```

---

## 🚀 Quickstart

### Installation

```bash
# From PyPI
pip install contract-agent

# Or from source for development
git clone https://github.com/MultiAgents/MultiAgents.git
cd MultiAgents
pip install -e .[dev]
```

### Environment Configuration

Create a `.env` file from the template:

```bash
cp .env.example .env
```

Export your preferred model provider keys:
```bash
export ANTHROPIC_API_KEY="sk-ant-..."
export OPENAI_API_KEY="sk-proj-..."
export GEMINI_API_KEY="AIza..."
export E2B_API_KEY="e2b_..." # Optional for cloud sandboxing
```

---

## 💻 CLI Usage (`cagent`)

The `cagent` CLI exposes high-level commands for building projects, running zero-token checks, and executing benchmarks.

```bash
# 1. Build an end-to-end task using the Contract Graph
cagent build "Implement Stripe webhook verification with signature matching in FastAPI" --workspace ./my_project

# 2. Run zero-token deterministic verification on an existing codebase
cagent verify --workspace ./my_project --compiler pytest

# 3. Run SWE-bench Lite benchmark evaluations
cagent bench --dataset princeton-nlp/SWE-bench_Lite --split test --max-instances 10 --output predictions.jsonl

# 4. Launch the FastAPI SSE Telemetry Server
cagent serve --host 0.0.0.0 --port 8000
```

---

## 📊 Benchmarks & Empirical Evaluation

MultiAgents achieves state-of-the-art software engineering benchmark efficiency by pairing high Pass@1 rates with drastically reduced token consumption:

| Architecture | Model Backbone | SWE-bench Lite (Pass@1) | Token Consumption (kTok/task) | Coordination Overhead |
| :--- | :--- | :---: | :---: | :---: |
| **Mesh Multi-Agent** (AutoGen/ChatDev) | GPT-4o | 18.2% | 428.5 | $O(N^2)$ Quadratic |
| **Monolithic SWE-Agent** | Claude 3.5 Sonnet | 27.3% | 196.2 | $O(N)$ Serial |
| **MultiAgents (`contract-agent`)** | Claude 3.7 Sonnet | **38.4%** | **44.8** | **$O(N)$ Contract Hub** |

---

## 🖥️ Real-Time Telemetry Dashboard

Launch the Next.js 14 real-time telemetry dashboard to inspect live node execution, contract SHA-256 signatures, worker manifests, and compiler outputs:

```bash
cd frontend
npm install
npm run dev
```

Navigate to `http://localhost:3000`.

---

## 🧪 Running Tests

```bash
# Run unit tests
pytest tests/unit -v

# Run full e2e pipeline tests
pytest tests/e2e -v

# Run Ruff linter and formatting
ruff check src/ tests/
ruff format --check src/ tests/
```

---

## 📜 Research Paper

Our paper *"Contract-Driven Multi-Agent Architectures: Linear Context Complexity and Deterministic Verification for Autonomous Software Engineering"* is located in the `paper/` directory.

To build the LaTeX paper:
```bash
cd paper
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

---

## 🤝 Contributing

We welcome contributions! Please review [CONTRIBUTING.md](CONTRIBUTING.md) and adhere to the contract-driven architecture invariants.

## 📄 License

MIT License © 2026 MultiAgents Contributors. See [LICENSE](LICENSE) for details.
