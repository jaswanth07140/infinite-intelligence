#!/usr/bin/env python3
"""
Helper functions used by the driver scripts.
"""

import re
from pathlib import Path
from typing import Iterable, List

def search_files(pattern: str, directory: Path | str = ".") -> List[str]:
    """
    Search all *.py files under *directory* for *pattern* (regular expression).

    Returns a list of strings in the form:
        "path/to/file.py: line_number: line_text"
    """
    regex = re.compile(pattern)
    matches: List[str] = []
    base_path = Path(directory)

    for py_file in base_path.rglob("*.py"):
        # Skip the helper file itself
        if py_file.name == Path(__file__).name:
            continue
        with py_file.open("r", encoding="utf-8") as f:
            for i, line in enumerate(f, start=1):
                if regex.search(line):
                    matches.append(f"{py_file}: {i}: {line.rstrip()}")

    return matches

if __name__ == "__main__":
    # Simple self‑test
    demo_pattern = r"train\(steps"
    print(f"Searching for pattern '{demo_pattern}' in the current directory...")
    results = search_files(demo_pattern)
    for r in results:
        print(r)
