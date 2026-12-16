#!/usr/bin/env python3
"""
Owner_tools_33.py – a tiny wrapper that runs the “search” command
of Owner_tools.py.

Usage (run this file):
    python Owner_tools_33.py

It will search all *.py files under the current working directory for
the regex pattern “train” and print the matches, exactly like running:

    python Owner_tools.py search "train"
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def run_search(pattern: str, directory: Path | None = None) -> None:
    """
    Execute the Owner_tools.py script with the “search” sub‑command.

    Parameters
    ----------
    pattern:
        The regular‑expression pattern to look for.
    directory:
        Optional base directory for the search. If omitted, the current
        working directory is used (the behaviour of Owner_tools.py).
    """
    # Build the argument list exactly as the command‑line tool expects.
    args = [sys.executable, "Owner_tools.py", "search", pattern]

    # If a specific directory was requested, we tell the helper to start
    # there by changing the working directory for the subprocess.
    cwd = str(directory) if directory is not None else None

    # Run the subprocess and forward its output to our console.
    # ``check=True`` will raise a CalledProcessError if the helper exits
    # with a non‑zero status (e.g. if no *.py files are found).
    subprocess.run(args, cwd=cwd, check=False)


def main() -> None:
    """Entry‑point for the script."""
    # ------------------------------------------------------------------
    # 1️⃣  Choose the pattern you want to search for.
    # ------------------------------------------------------------------
    pattern = "train"   # <-- edit this string to search for anything else

    # ------------------------------------------------------------------
    # 2️⃣  (Optional) Choose a different directory.
    # ------------------------------------------------------------------
    # directory = Path("/path/to/your/project")   # uncomment & set if needed
    directory = None  # None → use the current working directory

    # ------------------------------------------------------------------
    # 3️⃣  Run the search.
    # ------------------------------------------------------------------
    print(f'🔎  Searching for regex pattern "{pattern}" …')
    run_search(pattern, directory)


if __name__ == "__main__":
    main()
