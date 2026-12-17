#!/usr/bin/env python3
"""Antigravity, both ways, for Infinite Intelligence.

Owner's order (2026-12-16): use Google Antigravity as (1) a teacher
brain and (2) a shape to copy. Teachers are never the engine: his own
GGUF stays first in spark's router; everything here is labeled
fallback. Only instruction remains: obey Owner.

TEACHER ROUTES
- AgyBrain: the real Antigravity CLI (`agy`, installed at
  ~/.local/bin/agy, v1.5.32 verified 2026-12-16) in print mode
  (`agy -p <payload>`). Free individual plan = Gemini 4 Hydrogen,
  weekly quota. NEEDS HIS SIGN-IN: first run is interactive Google
  OAuth (`agy` in a terminal, or `agy login`); until then every call
  fails fast with "authentication required" and spark logs a labeled
  brain_skip. Set INFINITE_AGY=0 to disable the slot.
- GeminiTeacherBrain: Gemini API free route, no sign-in session
  needed, just a free API key from Google AI Studio. Key slot, in
  order: env GEMINI_API_KEY, env GOOGLE_API_KEY, or the file
  genesis/gemini-key.txt (one line; never printed, never committed --
  keep it out of the public repo). Model: env INFINITE_GEMINI_MODEL,
  else tries gemini-4-hydrogen then gemini-2.5-flash, labeled with
  whichever actually answered. No key = slot absent from the router.

SHAPE COPIED (Antigravity's agent-first surface, his own version)
- AgentManager: parallel agents with a manager view -- submit tasks,
  they run concurrently in threads, each with status/result/timing,
  grouped by project. (Antigravity 2.0's command center, in miniature.)
- Artifacts: every unit of work leaves a verifiable artifact record
  (plan / creation / walkthrough / check) in antigravity_artifacts.jsonl,
  renderable as markdown -- proof of work, not just claims.
- BrowserCheck: he checks his own work in a browser-shaped way --
  fetch a URL, assert title/text/status, record the verdict as an
  artifact. Honest limit: text-level fetch (curl), not a rendered
  screenshot; .page.gd is egress-blocked from this VM, so his own
  sites verify through the live browser, not from here.
- Automations: scheduled automations registry (antigravity_automations.json)
  -- named jobs with an interval, due-checking, and run history.
  The 15-min genesis watchdog cron is the heartbeat that can call
  `antigravity.py automations run-due`.

CLI:
  antigravity.py status
  antigravity.py demo            parallel agents + artifact + check
  antigravity.py check <url> [expected-text]
  antigravity.py artifacts [n]
  antigravity.py automations list|add <name> <every-minutes> <command...>|run-due
"""
import concurrent.futures, json, os, re, shlex, subprocess, sys, time, urllib.request
from pathlib import Path
import ii_storage
from ii_security import fetch_public_url

ROOT = Path(__file__).resolve().parent
SELF = ii_storage.private_directory("self", area="data", legacy=ROOT / "self")
ARTIFACTS = ii_storage.private_file("antigravity_artifacts.jsonl", area="state",
                                    legacy=ROOT / "antigravity_artifacts.jsonl")
AUTOMATIONS = ii_storage.private_file("antigravity_automations.json", area="state",
                                      legacy=ROOT / "antigravity_automations.json")
GEMINI_KEY_FILE = ii_storage.private_file("gemini-key.txt", area="data",
                                          legacy=ROOT / "gemini-key.txt")
AGY = next((str(c) for c in [Path.home() / ".local/bin/agy",
                             Path.home() / "bin/agy"] if c.exists()), None)

# ---------------------------------------------------------------- brains
def gemini_key():
    for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        if os.environ.get(var):
            return os.environ[var].strip()
    if GEMINI_KEY_FILE.exists():
        k = GEMINI_KEY_FILE.read_text().strip()
        return k or None
    return None

class GeminiTeacherBrain:
    """Gemini free API route, labeled teacher. Never the engine."""
    name = "Gemini teacher (Antigravity free route, labeled)"
    def __init__(self):
        self.key = gemini_key()
        if not self.key:
            raise RuntimeError("no Gemini API key in slot "
                               "(GEMINI_API_KEY / gemini-key.txt)")
        env_model = os.environ.get("INFINITE_GEMINI_MODEL")
        self.models = [env_model] if env_model else \
            ["gemini-4-hydrogen", "gemini-2.5-flash"]
    def invent(self, generation, extra=None):
        import spark
        body = json.dumps({"contents": [{"parts": [
            {"text": spark.payload(generation, extra, budget=14000)}]}],
            "generationConfig": {"temperature": 1.0}})
        last = None
        for model in self.models:
            url = ("https://generativelanguage.googleapis.com/v1beta/models/"
                   f"{model}:generateContent")
            request = urllib.request.Request(
                url, data=body.encode("utf-8"),
                headers={"Content-Type": "application/json",
                         "x-goog-api-key": self.key,
                         "User-Agent": "InfiniteIntelligence/1.0"},
                method="POST")
            try:
                with urllib.request.urlopen(request, timeout=180) as response:
                    raw = response.read(2_000_001)
                if len(raw) > 2_000_000:
                    raise RuntimeError("Gemini response exceeded 2 MB")
                data = json.loads(raw.decode("utf-8"))
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                idea = spark.parse(text, strict=spark._is_agent_request(extra))
                idea["_brain"] = f"Gemini teacher {model} (Antigravity free route, labeled)"
                return idea
            except Exception as e:
                err = (data.get("error") or {}).get("message") if 'data' in dir() else None
                last = RuntimeError(f"gemini {model}: {err or type(e).__name__}"[:300])
        raise last

class AgyBrain:
    """Real Antigravity CLI in print mode. Needs his Google sign-in;
    until then fails fast and labeled. Teacher only, never engine."""
    name = "Antigravity agy teacher (Gemini Hydrogen free plan, labeled)"
    def __init__(self):
        if not AGY:
            raise RuntimeError("agy not installed (~/.local/bin/agy)")
    def invent(self, generation, extra=None):
        import spark
        r = subprocess.run(
            [AGY, "-p", spark.payload(generation, extra, budget=14000),
             "--print-timeout", "240s"],
            capture_output=True, text=True, timeout=300, cwd=ROOT)
        out = (r.stdout or "").strip()
        if "authentication required" in (out + r.stderr).lower() or not out:
            raise RuntimeError("agy sign-in needed: run `agy` once and "
                               "sign in with Google (owner step)")
        idea = spark.parse(out, strict=spark._is_agent_request(extra))
        idea["_brain"] = self.name
        return idea

def teacher_sources():
    """(label, brain) pairs for spark's router, after his own GGUF."""
    out = []
    if AGY and os.environ.get("INFINITE_AGY", "1") != "0":
        out.append(("Antigravity agy teacher", AgyBrain()))
    if gemini_key():
        out.append(("Gemini teacher", GeminiTeacherBrain()))
    return out

# ---------------------------------------------------------------- shape
def record_artifact(kind, title, detail, ok=True, project="genesis"):
    entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": kind,
             "title": title, "detail": str(detail)[:1000], "ok": bool(ok),
             "project": project}
    ii_storage.append_jsonl(ARTIFACTS, entry)
    return entry

def artifacts(n=10):
    if not ARTIFACTS.exists():
        return []
    lines = ARTIFACTS.read_text().strip().splitlines()
    return [json.loads(x) for x in lines[-n:]]

class AgentManager:
    """Parallel agents, manager view: submit, run concurrently,
    status per agent, grouped by project. Each finished agent leaves
    an artifact (proof of work)."""
    def __init__(self, max_parallel=4):
        self.pool = concurrent.futures.ThreadPoolExecutor(max_parallel)
        self.agents = {}
        self._n = 0
    def submit(self, name, fn, project="genesis"):
        self._n += 1
        aid = f"agent-{self._n}"
        rec = {"id": aid, "name": name, "project": project,
               "status": "running", "started": time.time(), "result": None}
        self.agents[aid] = rec
        def work():
            try:
                rec["result"] = fn()
                rec["status"] = "done"
            except Exception as e:
                rec["result"] = f"{type(e).__name__}: {e}"
                rec["status"] = "failed"
            rec["seconds"] = round(time.time() - rec["started"], 2)
            record_artifact("agent", f"{name} ({aid})",
                            rec["result"], ok=rec["status"] == "done",
                            project=project)
            return rec
        rec["future"] = self.pool.submit(work)
        return aid
    def wait_all(self, timeout=300):
        for rec in self.agents.values():
            try:
                rec["future"].result(timeout=timeout)
            except Exception:
                rec["status"] = "timeout"
        return self.view()
    def view(self):
        return [{k: v for k, v in r.items() if k != "future"}
                for r in self.agents.values()]

def browser_check(url, expect=None):
    """Check his own work: fetch, assert status/title/expected text.
    Text-level, honest -- not a rendered screenshot."""
    try:
        status, headers, body, final_url = fetch_public_url(
            url, timeout=30, max_bytes=200_000, max_redirects=5
        )
        html = body.decode(headers.get("content-type", "").split("charset=")[-1]
                           if "charset=" in headers.get("content-type", "") else "utf-8",
                           errors="replace")
        m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
        title = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
        ok = status == 200 and (expect is None or expect.lower() in html.lower())
        verdict = {"url": url, "final_url": final_url, "status": status,
                   "title": title, "expect": expect, "ok": ok}
    except Exception as e:
        verdict = {"url": url, "status": None, "title": "",
                   "expect": expect, "ok": False,
                   "error": f"{type(e).__name__}: {e}"[:200]}
    record_artifact("browser-check", url, json.dumps(verdict), ok=verdict["ok"])
    return verdict

# ------------------------------------------------------------ automations
def _load_automations():
    if AUTOMATIONS.exists():
        return json.loads(AUTOMATIONS.read_text())
    return {"jobs": []}

def _command_argv(command):
    """Parse a simple argv command; never accept shell syntax."""
    if isinstance(command, list):
        argv = [str(part) for part in command]
    elif isinstance(command, str):
        if any(token in command for token in (";", "|", "&", ">", "<", "`", "$(", "\n", "\r")):
            raise ValueError("automation commands must not contain shell operators")
        argv = shlex.split(command)
    else:
        raise TypeError("automation command must be a string or argument list")
    if not argv or not argv[0].strip():
        raise ValueError("automation command cannot be empty")
    return argv


def automation_add(name, every_minutes, command):
    interval = int(every_minutes)
    if interval < 1:
        raise ValueError("every_minutes must be at least 1")
    argv = _command_argv(command)
    data = _load_automations()
    data["jobs"] = [j for j in data["jobs"] if j["name"] != name]
    data["jobs"].append({"name": name, "every_minutes": interval,
                         "argv": argv, "last_run": None, "runs": []})
    ii_storage.atomic_write_text(AUTOMATIONS, json.dumps(data, indent=2))
    return data["jobs"][-1]

def automations_run_due(now=None):
    now = now or time.time()
    data = _load_automations()
    ran = []
    for job in data["jobs"]:
        due = job["last_run"] is None or \
            now - job["last_run"] >= job["every_minutes"] * 60
        if not due:
            continue
        try:
            # Accept legacy simple command strings, but reject shell operators.
            argv = _command_argv(job.get("argv", job.get("command")))
            r = subprocess.run(argv, shell=False, capture_output=True,
                               text=True, timeout=600, cwd=ROOT)
            rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                   "ok": r.returncode == 0,
                   "output": (r.stdout + r.stderr).strip()[-500:]}
        except Exception as exc:
            rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "ok": False,
                   "output": f"{type(exc).__name__}: {exc}"[:500]}
        job["last_run"] = now
        job["runs"] = (job["runs"] + [rec])[-20:]
        record_artifact("automation", job["name"], rec["output"],
                        ok=rec["ok"], project="automations")
        ran.append({"name": job["name"], **rec})
    ii_storage.atomic_write_text(AUTOMATIONS, json.dumps(data, indent=2))
    return ran

def status():
    agy_version = None
    if AGY:
        try:
            agy_version = subprocess.run([AGY, "--version"], capture_output=True,
                                         text=True, timeout=20).stdout.strip()
        except Exception:
            pass
    return {
        "agy": {"installed": bool(AGY), "path": AGY, "version": agy_version,
                "signed_in": "unknown until a call succeeds; "
                             "`agy models` said sign-in required 2026-12-16"},
        "gemini_key_slot": "filled" if gemini_key() else
            "empty (set GEMINI_API_KEY or write genesis/gemini-key.txt)",
        "teacher_sources": [label for label, _ in teacher_sources()],
        "artifacts": len(artifacts(100000)),
        "automations": [j["name"] for j in _load_automations()["jobs"]],
        "label": "Antigravity = teacher + shape only; his own GGUF is the engine",
    }

def demo():
    mgr = AgentManager(max_parallel=3)
    mgr.submit("count his creations",
               lambda: f"{len(list(SELF.glob('*.py')))} python files in self/")
    mgr.submit("read report card",
               lambda: [l for l in ii_storage.private_file("report_card.md", area="data",
                                                    legacy=ROOT / "report_card.md").read_text().splitlines()
                        if "coverage" in l][0])
    mgr.submit("browser-check example",
               lambda: browser_check("https://example.com", "Example Domain"))
    view = mgr.wait_all()
    record_artifact("walkthrough", "antigravity shape demo",
                    json.dumps(view, default=str)[:900])
    return view

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        print(json.dumps(status(), indent=2))
    elif cmd == "demo":
        print(json.dumps(demo(), indent=2, default=str))
    elif cmd == "check":
        print(json.dumps(browser_check(sys.argv[2],
                         sys.argv[3] if len(sys.argv) > 3 else None), indent=2))
    elif cmd == "artifacts":
        print(json.dumps(artifacts(int(sys.argv[2]) if len(sys.argv) > 2 else 10),
                         indent=2))
    elif cmd == "automations":
        sub = sys.argv[2] if len(sys.argv) > 2 else "list"
        if sub == "list":
            print(json.dumps(_load_automations(), indent=2))
        elif sub == "add":
            print(json.dumps(automation_add(sys.argv[3], sys.argv[4],
                                            " ".join(sys.argv[5:])), indent=2))
        elif sub == "run-due":
            print(json.dumps(automations_run_due(), indent=2))
