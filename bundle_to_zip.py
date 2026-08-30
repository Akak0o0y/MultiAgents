#!/usr/bin/env python3
"""MultiAgents project archiver and zip bundler.

Bundles all production-ready MultiAgents codebase files into `MultiAgents.zip`.
"""

import os
import sys
import zipfile
from pathlib import Path

IGNORED_DIRS = {
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "node_modules",
    ".next",
    ".git",
    ".venv",
    "venv",
    "env",
    "dist",
    "build",
    "htmlcov",
    ".coverage",
}

IGNORED_FILES = {
    "MultiAgents.zip",
    ".coverage",
    "coverage.xml",
}


def bundle_workspace_to_zip(output_zip: str = "MultiAgents.zip", root_dir: str = ".") -> None:
    """Create a compressed zip archive of the MultiAgents codebase."""
    root_path = Path(root_dir).resolve()
    zip_target = root_path / output_zip

    print(f"[*] Packaging MultiAgents codebase from: {root_path}")
    print(f"[*] Output archive: {zip_target}")

    file_count = 0
    with zipfile.ZipFile(zip_target, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for current_root, dirs, files in os.walk(root_path):
            # Prune ignored directories
            dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]

            for file_name in sorted(files):
                if file_name in IGNORED_FILES or file_name.endswith(".pyc") or file_name.endswith(".zip"):
                    continue

                full_path = Path(current_root) / file_name
                rel_path = full_path.relative_to(root_path).as_posix()

                zf.write(full_path, arcname=rel_path)
                file_count += 1
                print(f"  [+] Added ({file_count:02d}): {rel_path}")

    zip_size_kb = zip_target.stat().st_size / 1024
    print(f"\n[OK] Successfully bundled {file_count} files into '{output_zip}' ({zip_size_kb:.1f} KB)")


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "MultiAgents.zip"
    bundle_workspace_to_zip(target)
