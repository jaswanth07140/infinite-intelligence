#!/usr/bin/env python3
"""
Owner_tools_39.py – a tiny driver that:

1️⃣ Searches all *.py files for the regex pattern ``train(steps``.
2️⃣ Creates a new file ``new_module.py`` with the minimal template
   defined in ``Owner_tools.py``.

Run it with:
    python Owner_tools_39.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# --------------------------------------------------------------------------- #
# Import the helper functions from the existing module.
# If the import fails, we exit with a clear error message.
# --------------------------------------------------------------------------- #
try:
    from Owner_tools import search_files, create_file
except ImportError as exc:  # pragma: no cover
    sys.stderr.write(f"❌  Could not import Owner_tools: {exc}\n")
    sys.exit(1)


def main() -> None:
    """Execute the two requested operations."""
    base_dir = Path.cwd()                     # work in the current directory

    # --------------------------------------------------------------
    # 1️⃣  SEARCH
    # --------------------------------------------------------------
    pattern = r"train\(steps"                 # the regex we are looking for
    print(f"\U0001F50E  Searching for pattern {pattern!r} …")
    search_files(pattern, base_dir)

    # --------------------------------------------------------------
    # 2️⃣  CREATE
    # --------------------------------------------------------------
    new_filename = "new_module.py"
    print(f"\n\U00002705  Creating file {new_filename!r} …")
    create_file(new_filename, base_dir)


if __name__ == "__main__":
    main()
