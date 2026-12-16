#!/usr/bin/env python3
"""
Owner_tools_39_39_42.py – a tiny driver that:

1️⃣ Searches all *.py files for the regex pattern ``train\(steps``.
2️⃣ Creates a new file ``new_module.py`` (or any name you choose) with the
   minimal template defined in ``Owner_tools.py``.

Run it with:
    python Owner_tools_39_39_42.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# --------------------------------------------------------------------------- #
# Import the helper functions from the existing module.
# If the import fails we exit with a clear error message.
# --------------------------------------------------------------------------- #
try:
    from Owner_tools import search_files, create_file
except ImportError as exc:  # pragma: no cover
    sys.stderr.write(f"❌ Could not import Owner_tools: {exc}\n")
    sys.exit(1)


def run_search(pattern: str, base_dir: Path) -> None:
    """Run the search helper on *base_dir* for *pattern*."""
    print(f"🔍  Searching for regex pattern: {pattern!r}\n")
    search_files(pattern, base_dir)


def run_create(filename: str, base_dir: Path) -> None:
    """Create *filename* inside *base_dir* using the template."""
    print(f"\n✅  Creating file: {filename!r}\n")
    create_file(filename, base_dir)


def main() -> None:
    """Entry‑point that performs the two required operations."""
    # ------------------------------------------------------------------- #
    # 1️⃣  SEARCH
    # ------------------------------------------------------------------- #
    base_dir = Path.cwd()                     # work in the current directory
    pattern = r"train\(steps"                 # the regex we are looking for
    run_search(pattern, base_dir)

    # ------------------------------------------------------------------- #
    # 2️⃣  CREATE
    # ------------------------------------------------------------------- #
    new_filename = "new_module.py"            # change if you want a different name
    run_create(new_filename, base_dir)


if __name__ == "__main__":
    main()
