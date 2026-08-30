"""Automated packager for arXiv and Journal manuscript submissions."""

import os
from pathlib import Path
import shutil
import tarfile

PAPER_DIR = Path("./paper")
OUTPUT_TAR = Path("./paper_arxiv.tar.gz")


def package_arxiv():
    """Bundles all LaTeX source files, bibliographies, and figures for arXiv."""
    print("[*] Packaging arXiv submission archive...")

    included_files = [
        "main.tex",
        "references.bib",
        "SUBMISSION_PLAN.md",
    ]

    with tarfile.open(OUTPUT_TAR, "w:gz") as tar:
        for fname in included_files:
            fpath = PAPER_DIR / fname
            if fpath.exists():
                tar.add(fpath, arcname=fname)
                print(f"  [+] Added: {fname}")

    print(f"[OK] arXiv submission package created: {OUTPUT_TAR.resolve()} ({OUTPUT_TAR.stat().st_size / 1024:.1f} KB)")
    print("     Ready for direct upload to https://arxiv.org/submit (cs.SE / cs.AI)")


if __name__ == "__main__":
    package_arxiv()
