#!/usr/bin/env python3
"""Luna teacher for Infinite Intelligence. Teacher, NEVER engine.

Owner order 2026-12-17: "make Luna teach Infinite Intelligence
everything" + "I want it to master everything".

Two honest teaching paths:
1. Luna's lesson set NOW: her 380-row teaching dataset
   (vision_dataset.json, the rows Luna 7B was trained on) imported
   into his lifetime + Supermemory, every lesson labeled Luna
   teacher. This works today, no GGUF needed.
2. Luna GGUF slot: when her retrained file lands in
   models/teachers/luna-7b.gguf (NOT models/ root -- that folder is
   his own brain only), she serves on port 8092 as a labeled
   teacher in the router, after his own GGUF, before other
   teachers. RAM here cannot hold two 7B servers at once, so Luna
   loads sequentially/on demand and never displaces his engine:
   if his server is up, Luna GGUF teaching waits.

Luna wears her name only after retrain scores >=9/12 held-out
(her original score). A stock model is never Luna.
"""
import json, subprocess, sys, time, urllib.request
from pathlib import Path
import ii_storage

ROOT = Path(__file__).resolve().parent
TEACHER_DIR = ROOT / "models" / "teachers"
LUNA_GGUF = TEACHER_DIR / "luna-7b.gguf"
LUNA_PORT = 8092
LUNA_SERVER = f"http://127.0.0.1:{LUNA_PORT}"
DATASET = (Path.home() / "workspace/zero-jarvis/engine-poc/"
           "kaggle-pack/vision_dataset.json")
LOG = ii_storage.private_file("luna_teacher_log.jsonl", area="state", legacy=ROOT / "luna_teacher_log.jsonl")
SERVER_LOG = ii_storage.private_file("luna-server.log", area="state", legacy=ROOT / "luna-server.log")
LABEL = "Luna teacher (labeled teacher, never engine)"

def log(entry):
    entry["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    entry["teacher"] = LABEL
    ii_storage.append_jsonl(LOG, entry)
    return entry

def status():
    return {"label": LABEL,
            "gguf_present": LUNA_GGUF.exists(),
            "gguf_path": str(LUNA_GGUF),
            "dataset_present": DATASET.exists(),
            "dataset_rows": (len(json.loads(DATASET.read_text()))
                             if DATASET.exists() else 0),
            "engine_rule": "his own GGUF first, always; Luna teaches only"}

def teach_dataset(limit=None):
    """Import Luna's 380 lessons into his memory, labeled."""
    rows = json.loads(DATASET.read_text())
    if limit:
        rows = rows[:limit]
    sys.path.insert(0, str(ROOT))
    import school
    facts, taught = [], 0
    for r in rows:
        q = (r.get("instruction") or "").strip()
        a = (r.get("output") or "").strip()
        if not q or not a:
            continue
        facts.append(f"Luna teacher lesson: {q} — {a}")
        taught += 1
    # Chunked remember(): lifetime semantic + Supermemory document.
    for i in range(0, len(facts), 40):
        school.remember(facts[i:i + 40],
                        f"Luna teacher lessons {i + 1}-{min(i + 40, len(facts))} "
                        f"of {len(facts)} (labeled teacher, never engine)")
    return log({"event": "luna_dataset_taught", "lessons": taught,
                "source_rows": len(rows)})

def _server_up():
    """Health is not identity: accept only the exact configured Luna GGUF."""
    try:
        with urllib.request.urlopen(LUNA_SERVER + "/health", timeout=2) as r:
            if json.loads(r.read()).get("status") != "ok":
                return False
        with urllib.request.urlopen(LUNA_SERVER + "/props", timeout=2) as r:
            model = json.loads(r.read()).get("model_path")
        return bool(model) and Path(model).resolve() == LUNA_GGUF.resolve()
    except Exception:
        return False

def _his_engine_up():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8091/health",
                                    timeout=2) as r:
            return json.loads(r.read()).get("status") == "ok"
    except Exception:
        return False

class LunaBrain:
    """Router source. Raises honestly when Luna GGUF is absent or
    his engine is occupying RAM (sequential serving only)."""
    name = LABEL
    def invent(self, generation, extra=None):
        if not LUNA_GGUF.exists():
            raise RuntimeError("Luna GGUF not present yet "
                               "(retrain pending); dataset lessons taught")
        if _his_engine_up() and not _server_up():
            raise RuntimeError("his engine is serving; Luna loads "
                               "sequentially, never displacing him")
        if not _server_up():
            server = Path.home() / "llama.cpp/current/llama-server"
            if not server.exists():
                raise RuntimeError("llama-server missing")
            with open(SERVER_LOG, "ab") as lf:
                subprocess.Popen([str(server), "-m", str(LUNA_GGUF),
                    "--host", "127.0.0.1", "--port", str(LUNA_PORT),
                    "-c", "2048", "-t", "3", "-tb", "3", "-fa", "on",
                    "--no-webui"], stdout=lf, stderr=lf,
                    start_new_session=True, cwd=ROOT)
            for _ in range(72):
                time.sleep(5)
                if _server_up():
                    break
            else:
                raise RuntimeError("Luna server did not come up")
        import spark
        body = json.dumps({"messages": [{"role": "user", "content":
            spark.payload(generation, extra, budget=2200)}],
            "max_tokens": 384, "temperature": 0.7}).encode()
        req = urllib.request.Request(LUNA_SERVER + "/v1/chat/completions",
                                     body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=900) as r:
            return spark.parse(spark._content(json.loads(r.read())))

def teacher_sources():
    return [(LABEL, LunaBrain())]

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        print(json.dumps(status(), indent=1))
    elif cmd == "teach":
        print(json.dumps(teach_dataset()))
    else:
        print("usage: luna_teacher.py status|teach"); sys.exit(2)
