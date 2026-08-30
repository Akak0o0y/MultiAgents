# Contributing to MultiAgents (`contract-agent`)

Thank you for your interest in contributing to MultiAgents! We are building the next generation of contract-driven, deterministic multi-agent systems for autonomous software engineering.

---

## 🏗️ Architectural Invariants to Maintain

When contributing code, you must preserve these four foundational principles:

1. **Contract-Driven Hub-and-Spoke:**
   - Coordination between sub-agents must occur via explicit, immutable TypeScript/OpenAPI contracts.
   - All contract modifications must be cryptographically hashed (SHA-256) and verified before worker dispatch.
   - Never implement unstructured conversational mesh chats between agents.

2. **Zero-Token Deterministic Verification:**
   - Compiler, test, and type-check steps must be executed natively in sandboxes (Docker / E2B / Subprocess) rather than asking LLMs to evaluate syntax correctness.

3. **Linear Context Scaling ($O(N)$):**
   - Worker agents must only receive the contract slice relevant to their assigned task.
   - Error feedback loops must only transmit localized $\pm 5$ AST line error slices, not entire project histories.

4. **No Placeholders:**
   - Every file, function, and test must be fully implemented. Never commit `# TODO` or placeholder comments.

---

## 🛠️ Local Development Setup

1. **Clone the Repository:**
   ```bash
   git clone https://github.com/MultiAgents/MultiAgents.git
   cd MultiAgents
   ```

2. **Create and Activate a Virtual Environment:**
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate
   ```

3. **Install Dependencies in Editable Mode:**
   ```bash
   pip install --upgrade pip
   pip install -e .[dev]
   ```

4. **Install Pre-Commit Hooks:**
   ```bash
   pre-commit install
   ```

---

## 🧪 Testing Guidelines

Before opening a pull request, ensure all tests pass:

```bash
# Run unit tests
pytest tests/unit -v

# Run end-to-end integration tests
pytest tests/e2e -v

# Check code formatting and linting
ruff check src tests
ruff format --check src tests
```

---

## 📋 Pull Request Flow

1. Fork the repository and create a new feature branch:
   ```bash
   git checkout -b feat/my-new-feature
   ```
2. Commit your changes following conventional commits (`feat:`, `fix:`, `docs:`, `refactor:`).
3. Ensure the PR template checklist is completed in full.
4. Submit the PR for maintainer review.
