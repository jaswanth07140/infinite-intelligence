#!/usr/bin/env python3
"""Goal-driven autonomous runner for Infinite Intelligence."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import time
from pathlib import Path
from typing import Any

import spark
from agent_runtime import AgentRuntime

ROOT = Path(__file__).resolve().parent
KILL = ROOT / "KILL"
ACTIVITY = ROOT / "agent_activity.jsonl"


def _event(record: dict[str, Any]) -> None:
    record["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with ACTIVITY.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def _memory_context(goal: str) -> dict[str, Any] | None:
    try:
        import supermemory
        memory = supermemory.Supermemory()
        matches = memory.search(goal, k=6)
        return {
            "label": supermemory.LABEL,
            "profile": memory.profile(),
            "relevant_memories": [item.get("content", "") for item in matches],
        }
    except Exception:
        return None

def _remember(goal: str, summary: str) -> None:
    try:
        import supermemory
        supermemory.Supermemory().add(
            f"Agent task: {goal}\nOutcome: {summary}",
            metadata={"type": "agent_task", "source": "agent.py"},
        )
    except Exception:
        pass


def run_goal(goal: str, max_steps: int = 40, mode: str | None = None,
             workspace: str | None = None) -> dict[str, Any]:
    if not goal.strip():
        raise ValueError("a goal is required")
    if max_steps < 1 or max_steps > 500:
        raise ValueError("max_steps must be between 1 and 500")

    runtime = AgentRuntime(workspace=workspace, mode=mode)
    brain = spark.pick_brain()
    history: list[dict[str, Any]] = []
    memory_context = _memory_context(goal)
    _event({"event": "task_started", "goal": goal, "mode": runtime.mode,
            "workspace": str(runtime.workspace), "max_steps": max_steps})
    last_summary = "step limit reached"

    for step in range(1, max_steps + 1):
        if KILL.exists():
            last_summary = "stopped by KILL switch"
            _event({"event": "task_stopped", "step": step, "reason": last_summary})
            return {"ok": False, "status": "stopped", "steps": step - 1,
                    "summary": last_summary}

        context = {
            "agent_goal": goal,
            "long_term_memory": memory_context,
            "agent_step": step,
            "agent_step_limit": max_steps,
            "available_tools": runtime.describe_tools(),
            "recent_tool_results": history[-8:],
            "agent_response_format": {
                "tool": {"name": "tool_name", "args": {}},
                "done": "final summary when the goal is complete",
            },
            "agent_note": (
                "Work autonomously toward the user's goal. Make a plan, use tools, "
                "inspect results, fix errors, and continue. Use one tool call per response. "
                "Do not claim an action succeeded unless its tool result says ok=true. "
                "When finished, return a done field with a concise factual summary."
            ),
        }
        try:
            action = brain.invent(step - 1, context)
        except Exception as exc:
            last_summary = f"model request failed: {type(exc).__name__}: {exc}"
            _event({"event": "model_error", "step": step, "error": last_summary})
            return {"ok": False, "status": "model_error", "steps": step - 1,
                    "summary": last_summary}

        if isinstance(action, dict) and action.get("done") is not None:
            last_summary = str(action["done"])
            _event({"event": "task_completed", "step": step, "summary": last_summary})
            _remember(goal, last_summary)
            return {"ok": True, "status": "completed", "steps": step,
                    "summary": last_summary}

        if isinstance(action, dict) and action.get("tool"):
            name = str(action["tool"])
            args = action.get("args") or {}
            result = runtime.call(name, args)
            # Keep outputs available to the model for reasoning; persist only
            # a compact audit record so private file contents are not copied
            # into a second long-lived activity log.
            history.append({"tool": name, "ok": result.get("ok"),
                            "result": result.get("result", result.get("error"))})
            _event({"event": "tool_call", "step": step, "tool": name,
                    "ok": result.get("ok"), "elapsed_seconds": result.get("elapsed_seconds")})
            print(json.dumps({"step": step, "tool": name, **result}, ensure_ascii=False))
            continue

        if isinstance(action, dict) and action.get("search"):
            result = spark.web_search(str(action["search"]))
            history.append({"tool": "web_search", "ok": not (isinstance(result, dict) and "error" in result), "result": result})
            _event({"event": "tool_call", "step": step, "tool": "web_search"})
            continue

        if isinstance(action, dict) and action.get("read"):
            result = runtime.call("read_file", {"path": str(action["read"])})
            history.append({"tool": "read_file", "ok": result.get("ok"), "result": result.get("result", result.get("error"))})
            _event({"event": "tool_call", "step": step, "tool": "read_file", "ok": result.get("ok")})
            continue

        if isinstance(action, dict) and action.get("code"):
            filename = Path(str(action.get("file") or "created.py")).name
            relpath = str(Path("self") / filename)
            saved = runtime.call("write_file", {"path": relpath, "content": str(action["code"])})
            history.append({"tool": "write_file", "ok": saved.get("ok"), "result": saved.get("result", saved.get("error"))})
            if saved.get("ok") and filename.endswith(".py") and runtime.trusted:
                executed = runtime.call("run_command", {
                    "command": shlex.join([os.sys.executable, str(runtime.workspace / relpath)]),
                    "timeout_seconds": 120,
                })
                history.append({"tool": "run_command", "ok": executed.get("ok"), "result": executed.get("result", executed.get("error"))})
            _event({"event": "generated_file", "step": step, "path": relpath, "saved": saved.get("ok")})
            continue

        last_summary = "model returned neither a tool call nor a completion"
        history.append({"tool": "invalid_response", "ok": False, "result": last_summary})
        _event({"event": "invalid_response", "step": step})

    _event({"event": "task_paused", "steps": max_steps, "summary": last_summary})
    _remember(goal, "Paused after " + str(max_steps) + " steps. Recent actions: " + json.dumps(history[-5:], ensure_ascii=False)[:3000])
    return {"ok": False, "status": "step_limit", "steps": max_steps,
            "summary": last_summary, "note": "Run the same goal again to continue; context is also retained in Supermemory when configured."}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a goal with Infinite Intelligence.")
    parser.add_argument("goal", nargs="?", help="What should the agent accomplish?")
    parser.add_argument("--steps", type=int, default=40, help="Maximum reasoning/tool steps (1-500).")
    parser.add_argument("--mode", choices=("workspace", "trusted"), default=None,
                        help="trusted grants the current OS account's permissions to tool commands.")
    parser.add_argument("--workspace", default=None, help="Agent workspace directory.")
    parser.add_argument("--list-tools", action="store_true")
    parser.add_argument("--stop", action="store_true", help="Create the stop switch.")
    parser.add_argument("--resume", action="store_true", help="Remove the stop switch.")
    args = parser.parse_args()

    if args.stop:
        KILL.write_text("stop\n", encoding="utf-8")
        print("Stop switch created.")
        return 0
    if args.resume:
        KILL.unlink(missing_ok=True)
        print("Stop switch removed.")
        return 0

    runtime = AgentRuntime(workspace=args.workspace, mode=args.mode)
    if args.list_tools:
        print(json.dumps({"mode": runtime.mode, "workspace": str(runtime.workspace),
                          "tools": runtime.describe_tools()}, indent=2))
        return 0
    if not args.goal:
        parser.error("provide a goal or use --list-tools")
    result = run_goal(args.goal, args.steps, args.mode, args.workspace)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
