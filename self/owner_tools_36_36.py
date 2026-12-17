#!/usr/bin/env python3
"""
owner_tools_36.py – a tiny driver that:
1️⃣ searches all *.py files for the pattern "train"
2️⃣ creates a new file named "awesome_module.py" with a starter template
"""

from __future__ import annotations

import sys
from pathlib import Path

# Import the actual implementations from the shared helper script.
# If the import fails we exit with a clear message.
try:
    from owner_tools import search_files, create_file
except Exception as exc:  # pragma: no cover
    sys.stderr.write(f"❌ Could not import owner_tools: {exc}\n")
    sys.exit(1)


def main() -> None:
    """Execute the two requested operations."""
    base_dir = Path.cwd()                     # work in the current directory

    # --------------------------------------------------------------
    # 1️⃣  SEARCH
    # --------------------------------------------------------------
    pattern = r"train"                        # regex we are looking for
    print(f"\U0001F50E  Searching for pattern {pattern!r} …")
    search_files(pattern, base_dir)

    # --------------------------------------------------------------
    # 2️⃣  CREATE
    # --------------------------------------------------------------
    new_filename = "awesome_module.py"
    print(f"\n\U00002705  Creating file {new_filename!r} …")
    create_file(new_filename, base_dir)


if __name__ == "__main__":
    main()
