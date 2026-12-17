#!/usr/bin/env python3
"""
owner_driver.py – a minimal “do everything” helper

Usage:
    python owner_driver.py search <pattern> [create <new_name>.py]
"""

import sys
import re
from pathlib import Path

def search_pattern(pattern: str) -> None:
    """Search all .py files in the current directory for the given regex."""
    regex = re.compile(pattern)
    hits = []

    for path in Path('.').rglob('*.py'):
        try:
            content = path.read_text(encoding='utf-8')
        except (UnicodeDecodeError, PermissionError):
            continue

        # Find all matches in the file
        for m in regex.finditer(content):
            # Store (file, line, match)
            line_no = content[:m.start()].count('\n') + 1
            line = content.splitlines()[line_no - 1].strip()
            hits.append((path, line_no, line, m.group(0)))

    if not hits:
        print(f"No matches for pattern: {pattern}")
        return

    # Pretty‑print the hits
    print(f"Matches for pattern: {pattern}")
    for file, lno, line, match in hits:
        print(f"{file}:{lno:4d}: {line}  ←  {match}")

def create_module(module_name: str) -> None:
    """Create a new Python file with a minimal template."""
    if not module_name.endswith('.py'):
        module_name += '.py'

    path = Path(module_name)
    if path.exists():
        print(f"{module_name} already exists – not overwriting.")
        return

    template = f'''#!/usr/bin/env python3
"""
{module_name} – created by owner_driver
"""

def main() -> None:
    print("Hello from {module_name}")

if __name__ == "__main__":
    main()
'''
    path.write_text(template, encoding='utf-8')
    path.chmod(0o755)
    print(f"Created new module: {module_name}")

def main(argv: list[str] | None = None) -> None:
    """Command‑line entry point."""
    if argv is None:
        argv = sys.argv[1:]

    if not argv:
        print(__doc__)
        sys.exit(0)

    # Simple command‑line parsing
    # Expected forms:
    #   search <regex>
    #   search <regex> create <new_name>.py
    cmd = argv[0]
    if cmd != 'search':
        print(f"Unknown command: {cmd}")
        sys.exit(1)

    if len(argv) < 2:
        print("Missing search pattern")
        sys.exit(1)

    pattern = argv[1]
    search_pattern(pattern)

    # Optional create part
    if len(argv) >= 4 and argv[2] == 'create':
        new_name = argv[3]
        create_module(new_name)

if __name__ == "__main__":
    main()
