#!/usr/bin/env python3
"""
Owner_tools_34.py – a tiny driver that demonstrates the two
operations from the README:

1️⃣  Search every *.py file for a regular‑expression pattern.
2️⃣  Create a new file with a minimal template.

The script simply calls the functions defined in `Owner_tools.py`
so that everything stays in one place.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Import the helper functions from the existing module.
# They are defined as `search_files` and `create_file`.
# If the import fails, the user will see a clear error message.
try:
    from Owner_tools import search_files, create_file
except ImportError as exc:
    sys.stderr.write(f"Error importing Owner_tools: {exc}\n")
    sys.exit(1)


def run_search(pattern: str, base_dir: Path) -> None:
    """Run the search helper on *base_dir* for *pattern*."""
    print(f"\U0001F50E  Searching for regex pattern: {pattern!r}")
    search_files(pattern, base_dir)


def run_create(filename: str, base_dir: Path) -> None:
    """Create *filename* inside *base_dir* using the template."""
    print(f"\U00002705  Creating file: {filename}")
    create_file(filename, base_dir)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Demo driver for Owner_tools – search & create."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # ---- search sub‑command -------------------------------------------------
    p_search = subparsers.add_parser(
        "search", help="Search all *.py files for a regex pattern."
    )
    p_search.add_argument(
        "pattern", type=str, help="Regular‑expression pattern to look for."
    )
    p_search.add_argument(
        "-d",
        "--directory",
        type=Path,
        default=Path.cwd(),
        help="Base directory to start the recursive search (default: cwd).",
    )

    # ---- create sub‑command -------------------------------------------------
    p_create = subparsers.add_parser(
        "create", help="Create a new file with a minimal template."
    )
    p_create.add_argument(
        "filename", type=str, help="Name of the file to create (e.g. new_module.py)."
    )
    p_create.add_argument(
        "-d",
        "--directory",
        type=Path,
        default=Path.cwd(),
        help="Directory where the new file will be placed (default: cwd).",
    )

    args = parser.parse_args(argv)

    if args.command == "search":
        run_search(args.pattern, args.directory)
    elif args.command == "create":
        run_create(args.filename, args.directory)


if __name__ == "__main__":
    main()
