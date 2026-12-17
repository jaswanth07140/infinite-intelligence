#!/usr/bin/env python3
"""Helper functions used by the driver scripts."""

import re
from pathlib import Path
from typing import Iterable, List


def search_files(pattern: str, directory: Path | str = ".") -> List[str]:
    """
    Search all *.py files under *directory* for *pattern* (regular expression).
    Return a list of strings describing the matches:  "path:line number: line text".
    """
    directory = Path(directory)
    results: List[str] = []

    regex = re.compile(pattern)
    for py_file in directory.rglob("*.py"):
        with py_file.open(encoding="utf-8") as f:
            for ln, line in enumerate(f, start=1):
                if regex.search(line):
                    results.append(f"{py_file}:{ln}:{line.rstrip()}")
    return results


def create_file(filename: str, content: str, directory: Path | str = ".") -> Path:
    """
    Create *filename* in *directory* with the supplied *content*.
    If the file already exists it will be overwritten.
    Return the full Path to the created file.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    file_path = directory / filename
    file_path.write_text(content, encoding="utf-8")
    return file_path
