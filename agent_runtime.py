#!/usr/bin/env python3
"""Tool runtime for Infinite Intelligence.

Modes:
- workspace (default): file operations stay inside II_AGENT_WORKSPACE.
- trusted: grants the agent the same local OS-user permissions as this process.

Trusted mode is powerful, not a sandbox. Commands can access, modify, or delete
anything the current OS account is permitted to access.
"""
from __future__ import annotations

import http.client
import ipaddress
import json
import os
import shlex
import shutil
import signal
import subprocess
import time
import socket
import ssl
import threading
import tempfile
import stat
from urllib.parse import urljoin, urlsplit
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent

# Keep untrusted tool inputs from consuming unbounded memory or disk.
MAX_READ_BYTES = 1_000_000
MAX_WRITE_BYTES = 1_000_000
MAX_APPEND_BYTES = 250_000
MAX_FILE_BYTES = 5_000_000
MAX_DIRECTORY_ENTRIES = 200
MAX_SEARCH_QUERY_CHARS = 4_000
MAX_FETCH_URL_CHARS = 8_192
MAX_COMMAND_CHARS = 16_000


class _PinnedHTTPConnection(http.client.HTTPConnection):
    """HTTP connection that connects only to the IP validated by the caller."""

    def __init__(self, host: str, port: int, pinned_ip: str, timeout: int = 30):
        super().__init__(host, port, timeout=timeout)
        self._pinned_ip = pinned_ip

    def connect(self) -> None:
        self.sock = socket.create_connection(
            (self._pinned_ip, self.port), self.timeout, self.source_address
        )


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPS connection with a pinned TCP destination and hostname TLS checks."""

    def __init__(self, host: str, port: int, pinned_ip: str, timeout: int = 30):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self._pinned_ip = pinned_ip

    def connect(self) -> None:
        sock = socket.create_connection(
            (self._pinned_ip, self.port), self.timeout, self.source_address
        )
        if self._tunnel_host:
            self.sock = sock
            self._tunnel()
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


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
            {"name": "read_file", "description": f"Read a text file up to {MAX_READ_BYTES} bytes. Args: path."},
            {"name": "write_file", "description": f"Create or replace a text file up to {MAX_WRITE_BYTES} bytes. Args: path, content."},
            {"name": "append_file", "description": f"Append up to {MAX_APPEND_BYTES} bytes; total file size is capped at {MAX_FILE_BYTES} bytes. Args: path, content."},
            {"name": "delete_file", "description": "Delete a file. Args: path."},
            {"name": "list_files", "description": f"List up to {MAX_DIRECTORY_ENTRIES} entries. Args: path (optional)."},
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
                # Read at most one byte beyond the cap. Do not load an arbitrarily
                # large file into memory just to truncate it afterwards.
                with path.open("rb") as handle:
                    data = handle.read(MAX_READ_BYTES + 1)
                if len(data) > MAX_READ_BYTES:
                    raise ValueError(
                        f"file exceeds the {MAX_READ_BYTES}-byte read limit; "
                        "split it into smaller files or inspect a smaller excerpt"
                    )
                result: Any = {
                    "path": str(path),
                    "content": data.decode("utf-8", errors="replace"),
                    "bytes": len(data),
                    "truncated": False,
                }
            elif name in {"write_file", "append_file"}:
                path = self._path(args.get("path"))
                content = args.get("content")
                if not isinstance(content, str):
                    raise TypeError("content must be text")
                encoded = content.encode("utf-8")
                if name == "write_file" and len(encoded) > MAX_WRITE_BYTES:
                    raise ValueError(f"write exceeds the {MAX_WRITE_BYTES}-byte limit")
                if name == "append_file":
                    if len(encoded) > MAX_APPEND_BYTES:
                        raise ValueError(f"append exceeds the {MAX_APPEND_BYTES}-byte per-call limit")
                    current_size = path.stat().st_size if path.exists() else 0
                    if current_size + len(encoded) > MAX_FILE_BYTES:
                        raise ValueError(f"append would exceed the {MAX_FILE_BYTES}-byte total file limit")
                path.parent.mkdir(parents=True, exist_ok=True)
                if name == "write_file":
                    # Replace atomically; generated workspace files default to private mode.
                    fd, temporary = tempfile.mkstemp(prefix=".ii-write-", suffix=".tmp", dir=path.parent)
                    temporary_path = Path(temporary)
                    try:
                        os.fchmod(fd, 0o600)
                        with os.fdopen(fd, "wb") as handle:
                            handle.write(encoded)
                            handle.flush()
                            os.fsync(handle.fileno())
                        os.replace(temporary_path, path)
                    except Exception:
                        temporary_path.unlink(missing_ok=True)
                        raise
                else:
                    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
                    try:
                        os.fchmod(fd, 0o600)
                        with os.fdopen(fd, "ab") as handle:
                            handle.write(encoded)
                            handle.flush()
                            os.fsync(handle.fileno())
                    except Exception:
                        # fdopen owns the descriptor once constructed; os.close is
                        # harmlessly avoided here to prevent double-closing it.
                        raise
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
                if not path.is_dir():
                    raise NotADirectoryError(str(path))
                # Bound enumeration before sorting so a huge directory cannot
                # force an unbounded list allocation.
                children = []
                for child in path.iterdir():
                    children.append(child)
                    if len(children) > MAX_DIRECTORY_ENTRIES:
                        break
                truncated = len(children) > MAX_DIRECTORY_ENTRIES
                entries = []
                for child in sorted(
                    children[:MAX_DIRECTORY_ENTRIES],
                    key=lambda item: (not stat.S_ISDIR(item.lstat().st_mode), item.name.casefold()),
                ):
                    metadata = child.lstat()
                    entries.append({
                        "name": child.name,
                        "path": str(child),
                        "directory": stat.S_ISDIR(metadata.st_mode),
                        "symlink": stat.S_ISLNK(metadata.st_mode),
                        "size": metadata.st_size if stat.S_ISREG(metadata.st_mode) else None,
                    })
                result = {
                    "path": str(path),
                    "entries": entries,
                    "truncated": truncated,
                    "limit": MAX_DIRECTORY_ENTRIES,
                }
            elif name == "make_directory":
                path = self._path(args.get("path"))
                path.mkdir(parents=True, exist_ok=True)
                result = {"directory": str(path)}
            elif name == "web_search":
                query = args.get("query")
                if not isinstance(query, str) or not query.strip():
                    raise ValueError("query must be non-empty text")
                if len(query) > MAX_SEARCH_QUERY_CHARS:
                    raise ValueError(f"search query exceeds the {MAX_SEARCH_QUERY_CHARS}-character limit")
                import spark
                result = spark.web_search(query)
                if isinstance(result, dict) and result.get("error"):
                    raise RuntimeError("web search failed: " + str(result["error"]))
            elif name == "fetch_url":
                result = self._fetch_url(args.get("url"))
            elif name == "run_command":
                result = self._run_command(args)
                if result.get("returncode") != 0 or result.get("timed_out") or result.get("stopped"):
                    reason = "stopped" if result.get("stopped") else "timed out" if result.get("timed_out") else "exited unsuccessfully"
                    return {"ok": False, "tool": name, "result": result,
                            "error": f"command {reason}",
                            "elapsed_seconds": round(time.time() - started, 3)}
            elif name == "install_package":
                if not self.trusted:
                    raise PermissionError("install_package requires II_AGENT_MODE=trusted")
                package = args.get("package")
                if not isinstance(package, str) or not package.strip():
                    raise ValueError("package must be non-empty text")
                result = self._run_command({"command": f"{shlex.quote(os.sys.executable)} -m pip install {shlex.quote(package)}", "timeout_seconds": 900})
                if result.get("returncode") != 0 or result.get("timed_out") or result.get("stopped"):
                    reason = "stopped" if result.get("stopped") else "timed out" if result.get("timed_out") else "exited unsuccessfully"
                    return {"ok": False, "tool": name, "result": result,
                            "error": f"package installation {reason}",
                            "elapsed_seconds": round(time.time() - started, 3)}
            else:
                raise ValueError(f"unknown tool: {name}")
            return {"ok": True, "tool": name, "result": result, "elapsed_seconds": round(time.time() - started, 3)}
        except Exception as exc:
            return {"ok": False, "tool": name, "error": f"{type(exc).__name__}: {exc}", "elapsed_seconds": round(time.time() - started, 3)}

    @staticmethod
    def _resolve_public_address(hostname: str, port: int) -> str:
        """Resolve once, reject non-public answers, and return the pinned IP."""
        try:
            records = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise ValueError("URL host could not be resolved") from exc
        addresses: list[str] = []
        for record in records:
            address = record[4][0].split("%", 1)[0]
            try:
                parsed_address = ipaddress.ip_address(address)
            except ValueError as exc:
                raise ValueError("URL host returned an invalid IP address") from exc
            if not parsed_address.is_global:
                raise PermissionError("fetch_url only accesses publicly routable hosts")
            if address not in addresses:
                addresses.append(address)
        if not addresses:
            raise ValueError("URL host did not resolve to a usable address")
        return addresses[0]

    @classmethod
    def _parse_public_url(cls, raw_url: str):
        if not isinstance(raw_url, str) or not raw_url.strip():
            raise ValueError("url must be non-empty text")
        if len(raw_url) > MAX_FETCH_URL_CHARS:
            raise ValueError(f"URL exceeds the {MAX_FETCH_URL_CHARS}-character limit")
        try:
            parsed = urlsplit(raw_url)
            port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
        except ValueError as exc:
            raise ValueError("URL contains an invalid host or port") from exc
        if (parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname
                or parsed.username or parsed.password or not 1 <= port <= 65535):
            raise ValueError("only public HTTP(S) URLs are supported")
        pinned_ip = cls._resolve_public_address(parsed.hostname, port)
        return parsed, pinned_ip, port

    @staticmethod
    def _validate_public_url(raw_url: str) -> str:
        # Retained for callers that only need validation. Fetches use the
        # returned pinned address directly rather than resolving the host twice.
        AgentRuntime._parse_public_url(raw_url)
        return raw_url

    def _fetch_url(self, raw_url: str) -> dict[str, Any]:
        url = raw_url
        redirects = 0
        redirect_statuses = {301, 302, 303, 307, 308}
        while True:
            parsed, pinned_ip, port = self._parse_public_url(url)
            hostname = parsed.hostname
            if not hostname:
                raise ValueError("URL has no hostname")
            path = parsed.path or "/"
            if parsed.query:
                path += "?" + parsed.query
            if parsed.scheme.lower() == "https":
                connection = _PinnedHTTPSConnection(hostname, port, pinned_ip, timeout=30)
            else:
                connection = _PinnedHTTPConnection(hostname, port, pinned_ip, timeout=30)
            try:
                connection.request("GET", path, headers={
                    "User-Agent": "InfiniteIntelligence/1.0",
                    "Accept": "text/html,application/xhtml+xml,text/plain,application/json,*/*",
                    "Accept-Encoding": "identity",
                    "Connection": "close",
                })
                response = connection.getresponse()
                if response.status in redirect_statuses:
                    location = response.getheader("Location")
                    if not location:
                        raise RuntimeError("public URL returned a redirect without a location")
                    if redirects >= 5:
                        raise RuntimeError("public URL exceeded the five-redirect limit")
                    next_url = urljoin(url, location)
                    next_parts = urlsplit(next_url)
                    if parsed.scheme.lower() == "https" and next_parts.scheme.lower() != "https":
                        raise PermissionError("fetch_url does not follow HTTPS redirects to HTTP")
                    url = next_url
                    redirects += 1
                    continue

                body = response.read(300_001)
                charset = response.headers.get_content_charset() or "utf-8"
                return {
                    "url": url,
                    "status": response.status,
                    "content_type": response.getheader("Content-Type"),
                    "content": body[:300_000].decode(charset, errors="replace"),
                    "truncated": len(body) > 300_000,
                    "redirects": redirects,
                    "resolved_ip": pinned_ip,
                }
            finally:
                connection.close()


    def _run_command(self, args: dict[str, Any]) -> dict[str, Any]:
        if not self.trusted:
            raise PermissionError("run_command requires II_AGENT_MODE=trusted; workspace mode intentionally does not run arbitrary host commands")
        command = args.get("command")
        if not isinstance(command, str) or not command.strip():
            raise ValueError("command must be non-empty text")
        if len(command) > MAX_COMMAND_CHARS:
            raise ValueError(f"command exceeds the {MAX_COMMAND_CHARS}-character limit")
        timeout = int(args.get("timeout_seconds", 120))
        if timeout < 1 or timeout > 3600:
            raise ValueError("timeout_seconds must be between 1 and 3600")

        process = subprocess.Popen(
            command, shell=True, cwd=str(self.workspace), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=(os.name == "posix"))
        output_tail = bytearray()
        output_bytes = 0

        def drain_output() -> None:
            nonlocal output_bytes
            assert process.stdout is not None
            while True:
                chunk = process.stdout.read(8192)
                if not chunk:
                    break
                output_bytes += len(chunk)
                output_tail.extend(chunk)
                if len(output_tail) > 50_000:
                    del output_tail[:-50_000]

        reader = threading.Thread(target=drain_output, name="ii-command-output", daemon=True)
        reader.start()
        try:
            import agent_state
            should_stop = agent_state.stop_requested
        except Exception:
            should_stop = lambda: False

        deadline = time.monotonic() + timeout
        timed_out = False
        stopped = False
        while process.poll() is None:
            if should_stop():
                stopped = True
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                break
            try:
                process.wait(timeout=min(0.2, remaining))
            except subprocess.TimeoutExpired:
                pass

        if timed_out or stopped:
            try:
                if os.name == "posix":
                    os.killpg(process.pid, signal.SIGTERM)
                else:
                    process.terminate()
            except ProcessLookupError:
                pass
            except OSError:
                process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                try:
                    if os.name == "posix":
                        os.killpg(process.pid, signal.SIGKILL)
                    else:
                        process.kill()
                except ProcessLookupError:
                    pass
                process.wait()
        else:
            process.wait()

        reader.join(timeout=3)
        if reader.is_alive():
            try:
                if os.name == "posix":
                    os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, OSError):
                pass
            reader.join(timeout=2)
        if process.stdout is not None:
            process.stdout.close()

        return {
            "returncode": process.returncode,
            "output": bytes(output_tail).decode("utf-8", errors="replace"),
            "output_bytes": output_bytes,
            "output_truncated": output_bytes > len(output_tail),
            "timed_out": timed_out,
            "stopped": stopped,
        }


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
