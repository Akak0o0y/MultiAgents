"""Single source of truth for the package version.

`pyproject.toml`, `cagent/__init__.py`, `cagent/main.py`, and `cagent/cli.py`
previously each carried their own hardcoded version and had drifted apart
(2.2.0 / 2.0.0 / 2.1.0 / 2.0.0). They all read this module instead; hatchling
picks it up via `[tool.hatch.version]`.
"""

__version__ = "2.2.0"
