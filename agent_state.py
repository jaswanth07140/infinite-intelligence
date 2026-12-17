"""Private, crash-safe state storage for the Infinite Intelligence agent."""
from __future__ import annotations
import errno, json, os, tempfile, time
from pathlib import Path
from typing import Any

def state_directory() -> Path:
    configured = os.environ.get("II_AGENT_STATE_DIR")
    if configured:
        return Path(configured).expanduser().resolve()
    data_home = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    return (data_home / "infinite-intelligence").expanduser().resolve()

STATE_DIR = state_directory()
TASK_FILE = STATE_DIR / "agent_task.json"
ACTIVITY_FILE = STATE_DIR / "agent_activity.jsonl"
STOP_FILE = STATE_DIR / "KILL"

def ensure_state_dir() -> Path:
    STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    try: STATE_DIR.chmod(0o700)
    except OSError: pass
    return STATE_DIR


def acquire_task_lock():
    """Acquire the single-run lock or fail immediately when another run is active."""
    ensure_state_dir()
    lock_path = STATE_DIR / "agent.lock"
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        if hasattr(os, "fchmod"):
            try:
                os.fchmod(fd, 0o600)
            except OSError:
                pass
        if os.name == "posix":
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            import msvcrt
            if os.fstat(fd).st_size == 0:
                os.write(fd, b"0")
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        return os.fdopen(fd, "r+")
    except OSError as exc:
        os.close(fd)
        if isinstance(exc, BlockingIOError) or exc.errno in {errno.EACCES, errno.EAGAIN}:
            raise RuntimeError("another Infinite Intelligence task is already running") from exc
        raise RuntimeError("could not acquire the Infinite Intelligence task lock") from exc


def release_task_lock(handle) -> None:
    """Release the task lock; process termination also releases OS file locks."""
    if handle is None:
        return
    try:
        if os.name == "posix":
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        else:
            import msvcrt
            os.lseek(handle.fileno(), 0, os.SEEK_SET)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    finally:
        handle.close()

def _secure_mode(path: Path) -> None:
    try: path.chmod(0o600)
    except OSError: pass

def append_event(record: dict[str, Any]) -> None:
    ensure_state_dir()
    payload = dict(record)
    payload.setdefault("ts", time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    data = (json.dumps(payload, ensure_ascii=False, default=str) + "\n").encode("utf-8")
    fd = os.open(ACTIVITY_FILE, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        view = memoryview(data)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise OSError("could not append complete activity event")
            view = view[written:]
        os.fchmod(fd, 0o600)
    finally: os.close(fd)

def save_task(task: dict[str, Any]) -> None:
    ensure_state_dir()
    fd, temporary = tempfile.mkstemp(prefix=".agent-task-", suffix=".tmp", dir=STATE_DIR)
    temp_path = Path(temporary)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(task, handle, ensure_ascii=False, indent=2, default=str)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, TASK_FILE)
        _secure_mode(TASK_FILE)
    except Exception:
        try: temp_path.unlink(missing_ok=True)
        finally: raise

def load_task() -> dict[str, Any] | None:
    if not TASK_FILE.is_file(): return None
    try:
        with TASK_FILE.open("r", encoding="utf-8") as handle: value = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"could not read saved task state: {TASK_FILE}") from exc
    if not isinstance(value, dict) or value.get("version") != 1:
        raise RuntimeError("saved task state has an unsupported or invalid format")
    if not isinstance(value.get("goal"), str) or not value["goal"].strip():
        raise RuntimeError("saved task state has no valid goal")
    step = value.get("step", 0)
    if isinstance(step, bool) or not isinstance(step, int) or step < 0:
        raise RuntimeError("saved task step is invalid")
    if not isinstance(value.get("history", []), list):
        raise RuntimeError("saved task history is invalid")
    if value.get("mode") not in (None, "workspace", "trusted"):
        raise RuntimeError("saved task mode is invalid")
    if value.get("workspace") is not None and not isinstance(value.get("workspace"), str):
        raise RuntimeError("saved task workspace is invalid")
    return value

def clear_task() -> None:
    TASK_FILE.unlink(missing_ok=True)

def request_stop() -> None:
    ensure_state_dir()
    fd = os.open(STOP_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, b"stop\n")
        os.fchmod(fd, 0o600)
    finally: os.close(fd)

def clear_stop() -> None:
    STOP_FILE.unlink(missing_ok=True)

def stop_requested() -> bool:
    return STOP_FILE.exists()


def task_running() -> bool:
    """Return whether another process currently holds the task lock."""
    try:
        handle = acquire_task_lock()
    except RuntimeError as exc:
        if "already running" in str(exc):
            return True
        raise
    release_task_lock(handle)
    return False

def status() -> dict[str, Any]:
    task = load_task()
    if task is None:
        return {"pending_task": False, "task_running": task_running(), "stop_requested": stop_requested(), "state_dir": str(STATE_DIR)}
    return {
        "pending_task": True, "task_running": task_running(), "stop_requested": stop_requested(),
        "goal": task.get("goal"), "status": task.get("status", "paused"),
        "completed_steps": task.get("step", 0),
        "history_entries": len(task.get("history", [])),
        "mode": task.get("mode"), "workspace": task.get("workspace"),
        "updated_at": task.get("updated_at"), "state_dir": str(STATE_DIR),
    }
