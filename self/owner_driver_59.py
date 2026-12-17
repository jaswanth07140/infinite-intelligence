#!/usr/bin/env python3
"""
owner_driver.py – a minimal “do everything” helper.

Usage:
    python owner_driver.py search <pattern> [create <new_name>.py]
"""

import sys
import re
from pathlib import Path

def search_pattern(pattern: str) -> None:
    regex = re.compile(pattern)
    hits = []
    for path in Path('.').rglob('*.py'):
        with path.open(encoding='utf-8') as f:
            for i, line in enumerate(f, start=1):
                if regex.search(line):
                    hits.append((path, i, line.rstrip()))
    if not hits:
        print(f"No matches found for pattern: {pattern}")
    else:
        print(f"Matches for pattern: {pattern}\n{'-'*60}")
        for file, line_no, content in hits:
            print(f"{file}:{line_no}: {content}")
        print(f"\nTotal hits: {len(hits)}")

def create_module(name: str) -> None:
    if not name.endswith('.py'):
        name += '.py'
    path = Path(name)
    if path.exists():
        print(f"File {name} already exists – not overwriting.")
        return
    content = f'''"""
Auto‑generated module: {name}
"""

def main() -> None:
    """Entry point for {name}."""
    print("Hello from {name} – ready to be customized!")

if __name__ == "__main__":
    main()
'''
    path.write_text(content, encoding='utf-8')
    print(f"Created {name}")

def main(argv: list[str] | None = None) -> None:
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        print(main.__doc__)
        return

    i = 0
    while i < len(argv):
        cmd = argv[i]
        if cmd == "search":
            i += 1
            if i >= len(argv):
                print("Error: pattern missing for search")
                return
            pattern = argv[i]
            search_pattern(pattern)
        elif cmd == "create":
            i += 1
            if i >= len(argv):
                print("Error: filename missing for create")
                return
            filename = argv[i]
            create_module(filename)
        else:
            print(f"Unknown command: {cmd}")
        i += 1

if __name__ == "__main__":
    main()
