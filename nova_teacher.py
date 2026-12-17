#!/usr/bin/env python3
"""Nova teacher for Infinite Intelligence — TEACHER ONLY, never the engine.

Owner order 2026-12-17: Nova also teaches him to master everything,
alongside Luna. His own GGUF (genesis/models/) remains the engine and
is always tried first in spark.RouterBrain.

Nova is the trained 14B (11/12 held-out). Her GGUF was lost from Kaggle
outputs (2026-12-16 check) and must be retrained + re-scored >=11/12
before wearing the Nova name again (see ../nova-teacher-retrain/).

Placement rule: Nova's file goes in genesis/teachers/, NEVER
genesis/models/ — spark.py labels everything in models/ as his own
GGUF. Separate llama-server port 8092 with exact-model verification,
same anti-mislabel rule as his engine port 8091.

Honest limit: Nova Q4_K_M is ~8.99 GB; this VM has ~7.8 GiB total and
his 7B engine is resident, so Nova cannot serve here alongside him.
The slot fails fast and labeled until (a) the retrained GGUF exists
AND (b) serving hardware/RAM is available (env NOVA_TEACHER_URL can
point at a Nova llama-server on bigger hardware, e.g. his Chromebook).
No stock model ever answers under Nova's name.
"""
import json, os, subprocess, urllib.request
from pathlib import Path
import ii_storage

ROOT = Path(__file__).resolve().parent
TEACHERS_DIR = ROOT / "teachers"
NOVA_GGUF = TEACHERS_DIR / "nova-14b.gguf"
PORT = 8092
URL = os.environ.get("NOVA_TEACHER_URL", f"http://127.0.0.1:{PORT}")
LABEL = "Nova teacher (14B, labeled teacher - never the engine)"
SERVER_LOG = ii_storage.private_file("nova-teacher-server.log", area="state", legacy=ROOT / "nova-teacher-server.log")

# Mastery curriculum Nova teaches (with Luna): everything, beyond the
# graduated 381 units. Lessons are labeled Nova-taught in memory.
MASTERY_TOPICS = [
    "advanced mathematics", "physics", "chemistry", "biology",
    "computer science and algorithms", "software engineering",
    "AI and machine learning", "engineering", "medicine and health",
    "law", "business and finance", "economics", "psychology",
    "philosophy", "history", "literature and writing", "languages",
    "art and music", "every career in depth", "research methods",
    "teaching others", "building and creating anything",
]


def status():
    return {
        "teacher": "Nova (14B, 11/12 held-out when last scored)",
        "role": "teacher only, never the engine; his own GGUF is first",
        "gguf_expected": str(NOVA_GGUF),
        "gguf_present": NOVA_GGUF.exists(),
        "gguf_bytes": NOVA_GGUF.stat().st_size if NOVA_GGUF.exists() else None,
        "server_url": URL,
        "server_model": _server_model(),
        "ready": _ready(),
        "blocker": None if _ready() else (
            "Nova GGUF missing (lost from Kaggle, retrain prepared in "
            "../nova-teacher-retrain/) and/or no serving RAM here "
            "(~8.99 GB model vs ~7.8 GiB VM with his 7B resident)"),
        "mastery_topics": MASTERY_TOPICS,
    }


def _server_model():
    try:
        with urllib.request.urlopen(URL + "/props", timeout=2) as r:
            return json.loads(r.read()).get("model_path")
    except Exception:
        return None


def _ready():
    # A model name containing "nova" is not proof of model identity.
    # Local servers must report the exact GGUF path. Remote servers are
    # accepted only when their exact reported path is pinned by the operator.
    model = _server_model()
    if not model:
        return False
    if NOVA_GGUF.exists():
        try:
            return Path(model).resolve() == NOVA_GGUF.resolve()
        except Exception:
            return False
    expected = os.environ.get("NOVA_EXPECTED_MODEL_PATH", "").strip()
    return bool(expected) and model == expected


def _ensure_server():
    if _ready():
        return True
    if not NOVA_GGUF.exists() or os.environ.get("NOVA_TEACHER_URL"):
        return False
    server = Path.home() / "llama.cpp/current/llama-server"
    if not server.exists():
        return False
    # Refuse to OOM his engine: need model size + headroom free.
    try:
        free = int(subprocess.run(
            ["awk", "/MemAvailable/{print $2}", "/proc/meminfo"],
            capture_output=True, text=True).stdout) * 1024
    except Exception:
        free = 0
    if free < NOVA_GGUF.stat().st_size + 1_000_000_000:
        return False
    with open(SERVER_LOG, "ab") as lf:
        subprocess.Popen([str(server), "-m", str(NOVA_GGUF),
                          "--host", "127.0.0.1", "--port", str(PORT),
                          "-c", "2048", "-t", "3", "-tb", "3",
                          "-fa", "on", "--no-webui"],
                         stdout=lf, stderr=lf, start_new_session=True,
                         cwd=ROOT)
    return _ready()


class NovaTeacherBrain:
    """Router-compatible teacher brain. Fails fast + labeled while
    Nova's retrained GGUF / serving hardware is unavailable."""
    name = LABEL

    def invent(self, generation, extra=None):
        if not _ensure_server():
            raise RuntimeError(
                "Nova teacher unavailable: retrained GGUF not present "
                f"at {NOVA_GGUF} or no serving RAM; slot labeled, "
                "no stock model substituted")
        import spark  # local: reuse payload/parse/_content exactly
        body = json.dumps({
            "messages": [{"role": "user", "content": spark.payload(
                generation, extra, budget=2200)}],
            "max_tokens": 384, "temperature": 0.7}).encode()
        req = urllib.request.Request(
            URL + "/v1/chat/completions", body,
            {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=900) as r:
            idea = spark.parse(spark._content(json.loads(r.read())))
        idea["_brain"] = LABEL
        return idea

    def teach(self, topic):
        """One labeled mastery lesson on a topic, for his memory.
        Raises (never fakes a lesson) while Nova is unavailable."""
        if not _ensure_server():
            raise RuntimeError(status()["blocker"])
        body = json.dumps({
            "messages": [{"role": "user", "content":
                          f"Teach Infinite Intelligence mastery of: {topic}. "
                          "Clear, deep, practical lesson with examples and "
                          "a check question."}],
            "max_tokens": 800, "temperature": 0.7}).encode()
        req = urllib.request.Request(
            URL + "/v1/chat/completions", body,
            {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=900) as r:
            data = json.loads(r.read())
        text = data["choices"][0]["message"]["content"]
        return {"teacher": LABEL, "topic": topic, "lesson": text}


def teacher_sources():
    """For spark.RouterBrain: [(label, brain)] after his own GGUF
    (and Luna's teacher slot when present)."""
    return [(LABEL, NovaTeacherBrain())]


if __name__ == "__main__":
    print(json.dumps(status(), indent=2))
