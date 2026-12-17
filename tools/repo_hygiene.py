#!/usr/bin/env python3
"""Read-only inventory of tracked runtime/generated artifacts.

This tool never deletes, stages, or modifies files. Review its report before
deciding whether tracked artifacts should be migrated or removed.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

RUNTIME_ROOTS = {"self", "experience", "jobs"}
RUNTIME_FILES = {
    "code_expert_state.json", "code_expert_log.jsonl",
    "experience_state.json", "experience_log.jsonl", "experience_report.md",
    "jobs_experience_log.jsonl", "jobs_report.md", "task_inbox.json",
    "mastery_state.json", "mastery_log.jsonl", "luna_teacher_log.jsonl",
    "luna-server.log", "nova-teacher-server.log", "provenance.jsonl",
    "state.json", "lifetime_memory.json", "supermemory_store.json",
    "eval_results.jsonl", "antigravity_artifacts.jsonl",
    "antigravity_automations.json", "day_log.jsonl", "developmental_log.jsonl",
    "dreams.jsonl", "attention.jsonl", "brain_index.json",
}


def classify_tracked_path(path: str) -> str | None:
    parts = Path(path).parts
    if not parts:
        return None
    if parts[0] in RUNTIME_ROOTS or parts[0] == "code_expert":
        return "generated_or_runtime_directory"
    if Path(parts[-1]).name in RUNTIME_FILES:
        return "runtime_state_or_log"
    if parts[0] in {".lock", ".life.lock", ".supermemory.lock"}:
        return "runtime_lock"
    return None


def inventory(root: str | Path = ".") -> dict:
    root = Path(root).resolve()
    completed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        capture_output=True, check=True,
    )
    paths = [item.decode("utf-8", errors="replace")
             for item in completed.stdout.split(b"\0") if item]
    findings = [
        {"path": path, "category": category}
        for path in paths
        if (category := classify_tracked_path(path)) is not None
    ]
    counts: dict[str, int] = {}
    for item in findings:
        counts[item["category"]] = counts.get(item["category"], 0) + 1
    return {
        "read_only": True,
        "tracked_file_count": len(paths),
        "flagged_count": len(findings),
        "category_counts": counts,
        "findings": findings,
        "warning": (
            "This is a filename-based inventory, not a secret scanner. "
            "It does not modify files or remove Git history."
        ),
    }


def main() -> None:
    print(json.dumps(inventory(), indent=2))


if __name__ == "__main__":
    main()
