#!/usr/bin/env python3
"""Private, migration-aware storage paths for Infinite Intelligence.

Runtime state belongs outside the public source checkout. Legacy files are
copied (never deleted) on first use so an existing installation keeps its data.
"""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path


def _root(area: str) -> Path:
    if area == "data":
        configured = os.environ.get("II_DATA_DIR")
        xdg = os.environ.get("XDG_DATA_HOME")
        fallback = Path.home() / ".local" / "share"
    elif area == "state":
        configured = os.environ.get("II_STATE_DIR")
        xdg = os.environ.get("XDG_STATE_HOME")
        fallback = Path.home() / ".local" / "state"
    else:
        raise ValueError("area must be 'data' or 'state'")
    root = Path(configured).expanduser() if configured else (
        Path(xdg).expanduser() if xdg else fallback
    ) / "infinite-intelligence"
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    _secure_dir(root)
    return root


def data_dir() -> Path:
    """Return the private XDG data directory (or II_DATA_DIR override)."""
    return _root("data")


def state_dir() -> Path:
    """Return the private XDG state directory (or II_STATE_DIR override)."""
    return _root("state")


def _secure_dir(path: Path) -> None:
    if os.name == "posix":
        try:
            path.chmod(0o700)
        except OSError:
            pass


def _safe_relative(name: str | Path) -> Path:
    relative = Path(name)
    if relative.is_absolute() or not relative.parts or any(p in {"", ".", ".."} for p in relative.parts):
        raise ValueError("private storage name must be a safe relative path")
    return relative


def _copy_private_file(source: Path, destination: Path) -> None:
    """Copy a legacy regular file atomically without following symlinks."""
    if source.is_symlink() or not source.is_file() or destination.exists():
        return
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(prefix=".ii-migrate-", dir=destination.parent)
    try:
        with os.fdopen(fd, "wb") as out, source.open("rb") as inp:
            shutil.copyfileobj(inp, out)
            out.flush()
            os.fsync(out.fileno())
        if os.name == "posix":
            os.chmod(temporary, 0o600)
        try:
            os.link(temporary, destination)
        except FileExistsError:
            pass
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def private_file(name: str | Path, *, area: str = "state",
                 legacy: str | Path | None = None) -> Path:
    """Resolve a private runtime file and copy its legacy checkout copy once."""
    relative = _safe_relative(name)
    destination = _root(area) / relative
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    _secure_dir(destination.parent)
    if not destination.exists() and legacy is not None:
        _copy_private_file(Path(legacy).expanduser(), destination)
    if destination.exists() and destination.is_file() and os.name == "posix":
        try:
            destination.chmod(0o600)
        except OSError:
            pass
    return destination


def private_directory(name: str | Path, *, area: str = "data",
                      legacy: str | Path | None = None) -> Path:
    """Resolve a private directory, copying legacy regular files once.

    Symlinks are deliberately skipped during migration so a checkout cannot
    redirect the copy outside the project or private data directory.
    """
    relative = _safe_relative(name)
    destination = _root(area) / relative
    if not destination.exists():
        destination.mkdir(parents=True, exist_ok=True, mode=0o700)
        if legacy is not None:
            source = Path(legacy).expanduser()
            if source.is_dir() and not source.is_symlink():
                for item in source.rglob("*"):
                    try:
                        if item.is_symlink():
                            continue
                        target = destination / item.relative_to(source)
                        if item.is_dir():
                            target.mkdir(parents=True, exist_ok=True, mode=0o700)
                            _secure_dir(target)
                        elif item.is_file():
                            _copy_private_file(item, target)
                    except OSError:
                        continue
    _secure_dir(destination)
    return destination


def atomic_write_text(path: str | Path, content: str, mode: int = 0o600) -> None:
    """Atomically replace a UTF-8 text file and restrict its permissions."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(prefix=".ii-write-", dir=target.parent)
    try:
        if os.name == "posix":
            os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        if os.name == "posix":
            target.chmod(mode)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def append_jsonl(path: str | Path, value: dict) -> None:
    """Append one JSONL record with private file permissions."""
    import json

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
    fd = os.open(target, flags, 0o600)
    try:
        if os.name == "posix":
            os.fchmod(fd, 0o600)
        payload = (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        view = memoryview(payload)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise OSError("could not append complete JSONL record")
            view = view[written:]
    finally:
        os.close(fd)
