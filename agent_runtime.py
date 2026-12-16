#!/usr/bin/env python3
"""Tool runtime for Infinite Intelligence.

Modes:
- workspace (default): file operations stay inside II_AGENT_WORKSPACE.
- trusted: grants the agent the same local OS-user permissions as this process.

Trusted mode is powerful, not a sandbox. Commands can access, modify, or delete
anything the current OS account is permitted to access.
"""
from __future__ import annotations

import ipaddress
import json
import os
import shlex
import shutil
import signal
import subprocess
import time
import socket
import urllib.request
from urllib.parse import urlparse
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent


class AgentRuntime:
    def __init__(self, workspace: str | Path | None = None, mode: str | None = None):
        self.mode = (mode or os.environ.get("II_AGENT_MODE", "workspace")).strip().lower()
        if self.mode not in {"workspace", "trusted"}:
            raise ValueError("II_AGENT_MODE must be 'workspace' or 'trusted'")
        configured = workspace or os.environ.get("II_AGENT_WORKSPACE")
        if not configured:
            data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
            configured = data_home / "infinite-intelligence" / "workspace"
        self.workspace = Path(configured).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True, mode=0o700)

    @property
    def trusted(self) -> bool:
        return self.mode == "trusted"

    def _path(self, raw: str) -> Path:
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("path must be a non-empty string")
        candidate = Path(raw).expanduser()
        resolved = (self.workspace / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()
        if not self.trusted:
            try:
                resolved.relative_to(self.workspace)
            except ValueError as exc:
                raise PermissionError("path is outside II_AGENT_WORKSPACE; use trusted mode only when you intend host access") from exc
        return resolved

    def describe_tools(self) -> list[dict[str, str]]:
        tools = [
            {"name": "read_file", "description": "Read a text file by path."},
            {"name": "write_file", "description": "Create or replace a text file. Args: path, content."},
            {"name": "append_file", "description": "Append text to a file. Args: path, content."},
            {"name": "delete_file", "description": "Delete a file. Args: path."},
            {"name": "list_files", "description": "List a directory. Args: path (optional)."},
            {"name": "make_directory", "description": "Create a directory. Args: path."},
            {"name": "web_search", "description": "Search the web. Args: query."},
            {"name": "fetch_url", "description": "Fetch a public HTTP(S) webpage. Args: url."},
        ]
        if self.trusted:
            tools.extend([
                {"name": "run_command", "description": "Run a shell command with the OS-user permissions of this process. Args: command, timeout_seconds (optional)."},
                {"name": "install_package", "description": "Install a Python package using pip. Args: package."},
            ])
        return tools

    def call(self, name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        args = args or {}
        if not isinstance(args, dict):
            raise TypeError("tool args must be an object")
        started = time.time()
        try:
            if name == "read_file":
                path = self._path(args.get("path"))
                if not path.is_file():
                    raise FileNotFoundError(str(path))
                content = path.read_text(encoding="utf-8", errors="replace")
                result: Any = {"path": str(path), "content": content[:200_000], "truncated": len(content) > 200_000}
            elif name in {"write_file", "append_file"}:
                path = self._path(args.get("path"))
                content = args.get("content")
                if not isinstance(content, str):
                    raise TypeError("content must be text")
                path.parent.mkdir(parents=True, exist_ok=True)
                if name == "write_file":
                    path.write_text(content, encoding="utf-8")
                else:
                    with path.open("a", encoding="utf-8") as handle:
                        handle.write(content)
                result = {"path": str(path), "bytes": path.stat().st_size}
            elif name == "delete_file":
                path = self._path(args.get("path"))
                if path.is_dir():
                    raise IsADirectoryError("delete_file only deletes files; use a reviewed command for directory removal")
                path.unlink()
                result = {"deleted": str(path)}
            elif name == "list_files":
                raw = args.get("path", ".")
                path = self._path(raw)
                entries = []
                for child in sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))[:500]:
                    entries.append({"name": child.name, "path": str(child), "directory": child.is_dir(), "size": child.stat().st_size if child.is_file() else None})
                result = {"path": str(path), "entries": entries}
            elif name == "make_directory":
                path = self._path(args.get("path"))
                path.mkdir(parents=True, exist_ok=True)
                result = {"directory": str(path)}
            elif name == "web_search":
                query = args.get("query")
                if not isinstance(query, str) or not query.strip():
                    raise ValueError("query must be non-empty text")
                import spark
                result = spark.web_search(query)
                if isinstance(result, dict) and result.get("error"):
                    raise RuntimeError("web search failed: " + str(result["error"]))
            elif name == "fetch_url":
                result = self._fetch_url(args.get("url"))
            elif name == "run_command":
                result = self._run_command(args)
                if result.get("returncode") != 0 or result.get("timed_out"):
                    raise RuntimeError("command failed or timed out")
            elif name == "install_package":
                if not self.trusted:
                    raise PermissionError("install_package requires II_AGENT_MODE=trusted")
                package = args.get("package")
                if not isinstance(package, str) or not package.strip():
                    raise ValueError("package must be non-empty text")
                result = self._run_command({"command": f"{shlex.quote(os.sys.executable)} -m pip install {shlex.quote(package)}", "timeout_seconds": 900})
                if result.get("returncode") != 0 or result.get("timed_out"):
                    raise RuntimeError("package installation failed or timed out")
            else:
                raise ValueError(f"unknown tool: {name}")
            return {"ok": True, "tool": name, "result": result, "elapsed_seconds": round(time.time() - started, 3)}
        except Exception as exc:
            return {"ok": False, "tool": name, "error": f"{type(exc).__name__}: {exc}", "elapsed_seconds": round(time.time() - started, 3)}

    @staticmethod
    def _validate_public_url(raw_url: str) -> str:
        if not isinstance(raw_url, str) or not raw_url.strip():
            raise ValueError("url must be non-empty text")
        parsed = urlparse(raw_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("only public HTTP(S) URLs are supported")
        try:
            addresses = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        except OSError as exc:
            raise ValueError("URL host could not be resolved") from exc
        for address in addresses:
            if not ipaddress.ip_address(address[4][0]).is_global:
                raise PermissionError("fetch_url only accesses publicly routable hosts")
        return raw_url

    def _fetch_url(self, raw_url: str) -> dict[str, Any]:
        runtime = self
        class PublicRedirectHandler(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                runtime._validate_public_url(newurl)
                return super().redirect_request(req, fp, code, msg, headers, newurl)
        url = self._validate_public_url(raw_url)
        request = urllib.request.Request(url, headers={"User-Agent": "InfiniteIntelligence/1.0"})
        opener = urllib.request.build_opener(PublicRedirectHandler())
        with opener.open(request, timeout=30) as response:
            body = response.read(300_001)
            charset = response.headers.get_content_charset() or "utf-8"
            return {
                "url": response.geturl(),
                "status": response.status,
                "content_type": response.headers.get("Content-Type"),
                "content": body[:300_000].decode(charset, errors="replace"),
                "truncated": len(body) > 300_000,
            }
    def _run_command(self, args: dict[str, Any]) -> dict[str, Any]:
        if not self.trusted:
            raise PermissionError("run_command requires II_AGENT_MODE=trusted; workspace mode intentionally does not run arbitrary host commands")
        command = args.get("command")
        if not isinstance(command, str) or not command.strip():
            raise ValueError("command must be non-empty text")
        timeout = int(args.get("timeout_seconds", 120))
        if timeout < 1 or timeout > 3600:
            raise ValueError("timeout_seconds must be between 1 and 3600")
        process = subprocess.Popen(
            command,
            shell=True,
            cwd=str(self.workspace),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            start_new_session=True,
        )
        try:
            output, _ = process.communicate(timeout=timeout)
            return {"returncode": process.returncode, "output": (output or "")[-50_000:]}
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            output, _ = process.communicate()
            return {"returncode": process.returncode, "timed_out": True, "output": (output or "")[-50_000:]}


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Inspect or call Infinite Intelligence runtime tools.")
    parser.add_argument("--mode", choices=("workspace", "trusted"), default=None)
    parser.add_argument("--workspace", default=None)
    parser.add_argument("--list-tools", action="store_true")
    parser.add_argument("--call", dest="tool")
    parser.add_argument("--args", default="{}")
    opts = parser.parse_args()
    runtime = AgentRuntime(opts.workspace, opts.mode)
    if opts.list_tools:
        print(json.dumps({"mode": runtime.mode, "workspace": str(runtime.workspace), "tools": runtime.describe_tools()}, indent=2))
        return 0
    if opts.tool:
        try:
            args = json.loads(opts.args)
        except json.JSONDecodeError as exc:
            parser.error(f"--args must be JSON: {exc}")
        print(json.dumps(runtime.call(opts.tool, args), indent=2))
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
