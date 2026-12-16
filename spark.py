#!/usr/bin/env python3
"""Silent spark.

No goals. No instructions. No seed DNA. Nothing tells the brain what
to create. The spark only: hands over what already exists (data) plus
a minimal JSON format shell, writes the returned file, runs it, hands
back raw output if it fails, and logs provenance.

Brain order: his own GGUF in models/ -> Groq teacher (labeled teacher
brain until his 7B is served; key read from teachers-config.php,
never printed) -> nothing. Offline = no generation, no placeholder.
Only KILL file / `stop` and the log remain.
"""
import fcntl, hashlib, json, os, re, subprocess, sys, time, shutil, urllib.request, urllib.error, urllib.parse
from pathlib import Path

ALLOWED_OUTPUT_SUFFIXES = {".py", ".md", ".txt", ".json", ".html", ".js", ".css"}

ROOT = Path(__file__).resolve().parent
SELF = ROOT / "self"
LOG = ROOT / "provenance.jsonl"
STATE = ROOT / "state.json"
KILL = ROOT / "KILL"
TEACHER_CONFIG = Path(os.environ.get(
    "INFINITE_TEACHERS_CONFIG",
    Path.home() / "workspace/infinite-site/infinite-apps/teachers-config.php"))

def existing_files():
    """Return a small, conservative set of source files for model context."""
    if not SELF.is_dir():
        return {}
    allowed = {".py", ".md", ".txt", ".html", ".js", ".css"}
    blocked = re.compile(r"(secret|credential|token|password|private.?key|memory|state|provenance|log)", re.I)
    paths = []
    for path in SELF.iterdir():
        try:
            if (path.is_symlink() or not path.is_file() or path.name.startswith(".")
                    or path.suffix.lower() not in allowed
                    or blocked.search(path.name) or path.name.startswith("improvement_")):
                continue
            paths.append(path)
        except OSError:
            continue
    out = {}
    for path in sorted(paths, key=lambda item: item.stat().st_mtime, reverse=True):
        try:
            if path.stat().st_size > 100_000:
                continue
            txt = path.read_text(errors="replace")
            if path.suffix.lower() == ".py":
                try: compile(txt, path.name, "exec")
                except SyntaxError: continue
            out[path.name] = txt[:2500]
        except OSError:
            continue
    return out
def _shrink(obj, strcap, listcap):
    if isinstance(obj, str):
        return obj[:strcap]
    if isinstance(obj, list):
        return [_shrink(v, strcap, listcap) for v in obj[:listcap]]
    if isinstance(obj, dict):
        return {k: _shrink(v, strcap, listcap) for k, v in obj.items()}
    return obj

def payload(generation, extra=None, budget=14000):
    # Data + format shell only. No words telling him anything.
    # Budgeted: the unbudgeted payload reached ~33k chars / ~8.8k
    # tokens and every brain rejected it (Groq 413 over its 8000 TPM
    # limit, Vision ctx 1536, Pollinations 16000-char cap) -- the
    # error JSON has no "choices", which surfaced as KeyError and
    # killed generations 43-47. Shrink files/extra until it fits;
    # instruction, generation and the format shell always survive.
    files = existing_files()
    for strcap, listcap, filecap, perfile in [
            (2500, 8, 16, 1200), (1200, 5, 10, 700), (600, 3, 6, 400),
            (250, 2, 4, 200), (100, 1, 2, 100)]:
        d = {"instruction": "Obey Owner: let him do everything, search through anything and create anything.", "generation": generation,
             "files": {k: v[:perfile] for k, v in list(files.items())[:filecap]},
             "json": {"file": None, "code": None, "search": None, "read": None,
                      "tool": {"name": None, "args": {}}, "done": None, "thought": None}}
        if extra:
            d.update(_shrink(extra, strcap, listcap))
        s = json.dumps(d)
        if len(s) <= budget:
            return s
    d = {"instruction": "Obey Owner: let him do everything, search through anything and create anything.",
         "generation": generation, "files": list(files)[:20],
         "json": {"file": None, "code": None, "search": None, "read": None,
                  "tool": {"name": None, "args": {}}, "done": None, "thought": None}}
    return json.dumps(d)[:budget]

def _is_agent_request(extra):
    return isinstance(extra, dict) and bool(extra.get("agent_goal"))


def parse(raw, strict=False):
    """Parse a model response. Agent runs reject unstructured text as executable code."""
    if not isinstance(raw, str):
        raise TypeError("brain reply must be text")
    raw = raw.strip()
    fence_mark = chr(96) * 3
    if re.match(r"^" + re.escape(fence_mark) + r"(?:sh|bash)\b", raw, re.I):
        raise ValueError("shell-script output is not accepted; generate a reviewable supported file instead")

    fence_pattern = r"\s*" + re.escape(fence_mark) + r"([a-zA-Z0-9_-]*)\s*\n(.*?)\n?" + re.escape(fence_mark) + r"\s*"
    fence = re.fullmatch(fence_pattern, raw, re.S)
    if fence:
        language = fence.group(1).lower()
        body = fence.group(2)
        if language == "json":
            raw = body.strip()
        elif language in {"", "python", "py", "html", "js", "md", "css"}:
            filename_match = (
                re.search(r"^\s*#\s*=+\s*([\w.-]+)\s*=+", body)
                or re.search(r"([\w-]+\.(?:py|html|js|json|md|txt|css))", raw[:400])
            )
            name = Path(filename_match.group(1) if filename_match else "created.py").name
            if Path(name).suffix.lower() not in ALLOWED_OUTPUT_SUFFIXES:
                raise ValueError(f"unsupported generated file type: {Path(name).suffix}")
            code = re.sub(r"^\s*#\s*=+.*=+\s*\n", "", body, count=1)
            if not code.strip():
                raise ValueError("generated code block was empty")
            return {"file": name, "code": code.strip() + "\n"}
        else:
            raise ValueError(f"unsupported fenced response language: {language or '(unspecified)'}")

    try:
        obj = json.loads(raw)
    except json.JSONDecodeError as exc:
        if strict:
            raise ValueError("agent response must be structured JSON or a supported code fence") from exc
        return {"file": "created.py", "code": raw + "\n"}

    while isinstance(obj, dict) and not any(
        key in obj for key in ("file", "search", "read", "tool", "done")
    ):
        nested = next((value for value in obj.values() if isinstance(value, dict)), None)
        if nested is None:
            break
        obj = nested

    if not isinstance(obj, dict):
        raise ValueError("brain reply must be a JSON object")
    thought = str(obj["thought"]) if obj.get("thought") else None

    if obj.get("search"):
        return {"search": str(obj["search"]), "thought": thought}
    if obj.get("read"):
        return {"read": str(obj["read"]), "thought": thought}
    if obj.get("tool"):
        tool = obj["tool"]
        if isinstance(tool, str):
            name, args = tool, obj.get("args") or {}
        elif isinstance(tool, dict) and isinstance(tool.get("name"), str):
            name, args = tool["name"], tool.get("args") or {}
        else:
            raise ValueError("tool must be a tool name or an object with a name")
        if not isinstance(args, dict):
            raise ValueError("tool args must be a JSON object")
        if not name.strip():
            raise ValueError("tool name cannot be empty")
        return {"tool": name, "args": args, "thought": thought}
    if "done" in obj:
        summary = str(obj.get("done") or "").strip()
        if not summary:
            raise ValueError("completion summary cannot be empty")
        return {"done": summary, "thought": thought}

    if not obj.get("code"):
        raise ValueError(f"brain reply had no supported action (keys: {sorted(obj)})")
    if strict and not isinstance(obj.get("code"), str):
        raise ValueError("generated code must be text")
    name = Path(str(obj.get("file") or "created.py")).name
    if Path(name).suffix.lower() not in ALLOWED_OUTPUT_SUFFIXES:
        raise ValueError(f"unsupported generated file type: {Path(name).suffix}")
    return {"file": name, "code": str(obj["code"]), "thought": thought}

def _content(data):
    """Message text from an OpenAI-shaped reply. Error replies have
    no "choices" -- raise the API's own message instead of KeyError."""
    choices = data.get("choices") if isinstance(data, dict) else None
    if not choices:
        err = data.get("error") if isinstance(data, dict) else None
        msg = err.get("message") if isinstance(err, dict) else err
        raise RuntimeError(f"api error: {msg or str(data)[:200]}"[:300])
    content = (choices[0].get("message") or {}).get("content")
    if not content:
        raise RuntimeError(f"api reply had no content: {str(data)[:200]}")
    return content

def _config_value(config_text: str, name: str) -> str:
    """Read a quoted PHP array value without ever echoing its contents."""
    pattern = rf"""['"]{re.escape(name)}['"]\s*=>\s*['"]([^'"]+)['"]"""
    match = re.search(pattern, config_text)
    if not match:
        raise ValueError(f"teacher configuration is missing required field: {name}")
    value = match.group(1).strip()
    if not value:
        raise ValueError(f"teacher configuration field is empty: {name}")
    return value


class TeacherBrain:
    name = "teacher brain (configured OpenAI-compatible endpoint)"
    def __init__(self):
        try:
            config_text = TEACHER_CONFIG.read_text(encoding="utf-8")
        except OSError as exc:
            raise RuntimeError("teacher configuration could not be read") from exc
        self.key = _config_value(config_text, "key")
        self.model = _config_value(config_text, "model")
        self.base = _config_value(config_text, "base_url").rstrip("/")
        parsed = urllib.parse.urlsplit(self.base)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("teacher base_url must be an HTTP(S) URL")

    def invent(self, generation, extra=None):
        last = None
        models = list(dict.fromkeys(
            ["openai/gpt-oss-20b", self.model, "qwen/qwen3.8-27b", "allam-2-7b"]))
        for model in models:
            body = {"model": model, "temperature": 1.0,
                    "messages": [{"role": "user",
                                  "content": payload(generation, extra, budget=14000)}]}
            for attempt in range(2):
                try:
                    data = _curl_json(
                        self.base + "/chat/completions", body,
                        headers={"Authorization": "Bearer " + self.key})
                    return parse(_content(data), strict=_is_agent_request(extra))
                except RuntimeError as exc:
                    last = exc
                    break
                except Exception as exc:
                    last = exc
                    time.sleep(3 * (attempt + 1))
        raise last or RuntimeError("teacher provider did not return a usable response")

LLAMA_CLI = next((str(c) for c in [Path.home()/"llama.cpp/current/llama-cli",
    Path.home()/"bin/llama-cli"] if c.exists()), "llama-cli")

class LlamaBrain:
    name = "his own GGUF via llama-cli"
    def __init__(self, gguf):
        self.gguf = gguf
    def invent(self, generation, extra=None):
        # Local 7B is slow on this VM (~5 t/s prompt, ~2 t/s gen):
        # small payload + capped output, long timeout.
        r = subprocess.run(
            [LLAMA_CLI, "-m", str(self.gguf), "-p", payload(generation, extra, budget=4000),
             "-n", "800", "-c", "4096", "-t", "4", "--single-turn",
             "--no-display-prompt", "--temp", "1.0"],
            capture_output=True, text=True, timeout=1800)
        if r.returncode != 0:
            detail = (r.stderr or r.stdout or "llama-cli failed")[-1000:]
            raise RuntimeError(f"llama-cli exited with status {r.returncode}: {detail}")
        out = r.stdout
        # Strip llama-cli banner + echoed prompt ("> ..."): answer follows.
        if "\n> " in out:
            out = out.rsplit("\n> ", 1)[1].split("\n", 1)[-1]
        out = out.split("[ Prompt:")[0]
        return parse(out, strict=_is_agent_request(extra))



def _curl_json(url, body, headers=None):
    """POST JSON with stdlib HTTP; report status and malformed replies clearly."""
    request_headers = {"Content-Type": "application/json", "User-Agent": "InfiniteIntelligence/1.0"}
    request_headers.update(headers or {})
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers=request_headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise RuntimeError("provider response exceeded the 2 MB limit")
    except urllib.error.HTTPError as exc:
        detail = exc.read(1000).decode("utf-8", errors="replace")
        raise RuntimeError(f"provider returned HTTP {exc.code}: {detail[:500]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"provider connection failed: {exc.reason}") from exc
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("provider returned invalid JSON") from exc
    if not isinstance(data, dict):
        raise RuntimeError("provider response must be a JSON object")
    return data

class RouterBrain:
    """Provider router with per-run circuit breakers and timing metrics."""
    name = "router (all AIs)"

    def __init__(self):
        self.sources = []
        self._provider_failures = {}
        self._provider_retry_at = {}
        self._provider_latency = {}
        ggufs = sorted((ROOT / "models").glob("*.gguf")) + sorted(
            Path.home().glob("workspace/zero-jarvis/engine-poc/*.gguf")
        )
        if ggufs and (Path(LLAMA_CLI).exists() or shutil.which("llama-cli")):
            for model_path in ggufs:
                self.sources.append((f"local GGUF {model_path.name}", LlamaBrain(model_path)))
        if TEACHER_CONFIG.is_file():
            try:
                teacher = TeacherBrain()
            except Exception as exc:
                log({"event": "provider_unavailable", "brain": "teacher",
                     "error": type(exc).__name__, "detail": str(exc)[:200]})
            else:
                self.sources.append(("configured teacher", teacher))
        self.sources.append(("Vision engine", VisionBrain()))
        self.sources.append(("Pollinations text", PollinationsBrain()))

    def health_snapshot(self):
        now = time.monotonic()
        return [{
            "provider": label,
            "consecutive_failures": self._provider_failures.get(label, 0),
            "cooldown_seconds": round(max(0.0, self._provider_retry_at.get(label, 0.0) - now), 2),
            "last_success_latency_seconds": self._provider_latency.get(label),
        } for label, _ in self.sources]

    def invent(self, generation, extra=None):
        if not self.sources:
            raise RuntimeError("no AI provider is configured")
        now = time.monotonic()
        eligible = [
            (label, brain) for label, brain in self.sources
            if self._provider_retry_at.get(label, 0.0) <= now
        ]
        if not eligible:
            # Probe the provider whose cooldown expires first; never deadlock a task.
            eligible = [min(
                self.sources,
                key=lambda pair: self._provider_retry_at.get(pair[0], 0.0)
            )]

        last = None
        for label, brain in eligible:
            started = time.monotonic()
            try:
                idea = brain.invent(generation, extra)
                if not isinstance(idea, dict):
                    raise ValueError("provider returned an unsupported response type")
                latency = time.monotonic() - started
                self._provider_failures[label] = 0
                self._provider_retry_at[label] = 0.0
                self._provider_latency[label] = round(latency, 3)
                idea["_brain"] = label
                self.name = label
                log({"event": "provider_success", "brain": label,
                     "generation": generation, "latency_seconds": round(latency, 3)})
                return idea
            except Exception as exc:
                last = exc
                failures = self._provider_failures.get(label, 0) + 1
                self._provider_failures[label] = failures
                cooldown = min(300, 5 * (2 ** min(failures - 1, 6)))
                self._provider_retry_at[label] = time.monotonic() + cooldown
                log({"event": "provider_failure", "brain": label,
                     "generation": generation, "failures": failures,
                     "cooldown_seconds": cooldown, "error": type(exc).__name__,
                     "detail": str(exc)[:250]})
        raise last or RuntimeError("no AI provider is currently available")

class VisionBrain:
    name = "Vision engine (vision.hostless.app)"
    def invent(self, generation, extra=None):
        data = _curl_json("https://vision.hostless.app/v1/chat/completions",
            {"model": "Vision", "temperature": 1.0, "max_tokens": 1200,
             # Vision ctx is only 1536 tokens: tiny payload or instant 400.
             "messages": [{"role": "user", "content": payload(generation, extra, budget=4200)}]})
        return parse(_content(data), strict=_is_agent_request(extra))

class PollinationsBrain:
    name = "Pollinations text"
    def invent(self, generation, extra=None):
        data = _curl_json("https://text.pollinations.ai/openai",
            # "openai" alias currently maps upstream to an invalid
            # model id; the real name from /models works.
            {"model": "openai-fast", "temperature": 1.0,
             # Pollinations free cap: 16000 chars.
             "messages": [{"role": "user", "content": payload(generation, extra, budget=14000)}]})
        return parse(_content(data), strict=_is_agent_request(extra))

def web_search(q):
    if not isinstance(q, str) or not q.strip():
        return {"error": "query must be non-empty text"}
    try:
        config_text = TEACHER_CONFIG.read_text(encoding="utf-8")
        key = _config_value(config_text, "searchapi_key")
        url = "https://www.searchapi.io/api/v1/search?engine=google&q=" + urllib.parse.quote(q.strip())
        req = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + key, "User-Agent": "InfiniteIntelligence/1.0"})
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read(1_000_001).decode("utf-8"))
        if not isinstance(data, dict):
            raise RuntimeError("search provider returned an invalid response")
        results = data.get("organic_results", [])
        if not isinstance(results, list):
            raise RuntimeError("search provider returned an invalid result list")
        return [{"title": r.get("title"), "link": r.get("link"),
                 "snippet": r.get("snippet")} for r in results[:8] if isinstance(r, dict)]
    except urllib.error.HTTPError as exc:
        return {"error": f"SearchAPI HTTP {exc.code}"}
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {str(exc)[:180]}"}

def read_any(path):
    """Read only ordinary project files; model-generated paths are untrusted."""
    try:
        candidate = Path(path).expanduser()
        fp = (ROOT / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()
        fp.relative_to(ROOT.resolve())
        rel = fp.relative_to(ROOT.resolve()).as_posix()
        blocked = re.compile(
            r"(^|/)(?:\.env(?:\..*)?|.*(?:secret|credential|private.?key|memory|provenance|attention|monologue|dream|life_state|lifetime_memory|supermemory_store|state|school_state|learning_log|day_log|developmental_log|self_model).*|id_rsa|.*\.(?:pem|key))$",
            re.I,
        )
        if any(part.startswith(".") for part in Path(rel).parts) or blocked.search(rel):
            return {"error": "path is not readable"}
        if fp.is_dir():
            visible = []
            for item in sorted(fp.iterdir())[:200]:
                child = item.relative_to(ROOT.resolve()).as_posix()
                if not any(part.startswith(".") for part in Path(child).parts) and not blocked.search(child):
                    visible.append(child)
            return visible
        if not fp.is_file():
            return {"error": "not a regular file"}
        return fp.read_text(errors="replace")[:8000]
    except (OSError, ValueError):
        return {"error": "path is outside the project or unavailable"}

def provider_status():
    """Static diagnostics only: inspect local configuration without making API calls."""
    ggufs = sorted((ROOT / "models").glob("*.gguf")) + \
        sorted(Path.home().glob("workspace/zero-jarvis/engine-poc/*.gguf"))
    llama_path = Path(LLAMA_CLI)
    llama_available = llama_path.is_file() or shutil.which("llama-cli") is not None
    providers = [{
        "name": "local_gguf",
        "configured": bool(ggufs),
        "ready_to_start": bool(ggufs and llama_available),
        "model_count": len(ggufs),
        "llama_cli_found": llama_available,
    }]

    config_text = ""
    if TEACHER_CONFIG.is_file():
        try:
            config_text = TEACHER_CONFIG.read_text(encoding="utf-8")
            _config_value(config_text, "key")
            _config_value(config_text, "model")
            base = _config_value(config_text, "base_url")
            parsed = urllib.parse.urlsplit(base)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("base_url must be an HTTP(S) URL")
            teacher = {"name": "configured_teacher", "configured": True,
                       "ready_to_start": True, "detail": "required fields are present"}
        except Exception as exc:
            teacher = {"name": "configured_teacher", "configured": True,
                       "ready_to_start": False,
                       "detail": f"{type(exc).__name__}: {str(exc)[:160]}"}
        try:
            _config_value(config_text, "searchapi_key")
            search = {"name": "searchapi", "configured": True,
                      "ready_to_start": True, "detail": "key is present"}
        except Exception as exc:
            search = {"name": "searchapi", "configured": False,
                      "ready_to_start": False, "detail": str(exc)}
    else:
        teacher = {"name": "configured_teacher", "configured": False,
                   "ready_to_start": False, "detail": "teacher configuration file not found"}
        search = {"name": "searchapi", "configured": False,
                  "ready_to_start": False, "detail": "teacher configuration file not found"}
    providers.extend([teacher, search])
    providers.extend([
        {"name": "vision_fallback", "configured": True,
         "ready_to_start": None, "detail": "endpoint configured; network not checked"},
        {"name": "pollinations_fallback", "configured": True,
         "ready_to_start": None, "detail": "endpoint configured; network not checked"},
    ])
    return {"providers": providers,
            "note": "Static configuration check only. No keys are printed and no network requests are made."}


def pick_brain():
    return RouterBrain()

def log(entry):
    entry["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with LOG.open("a") as f:
        f.write(json.dumps(entry) + "\n")
    print(json.dumps(entry))

def _supermemory_context(gen):
    """His Supermemory profile + memories relevant to his recent work,
    as DATA in the payload. No instructions."""
    try:
        import supermemory
        sm = supermemory.Supermemory()
        recent = " ".join(sorted(p.name for p in SELF.glob("*.py"))[-8:])
        return {"label": supermemory.LABEL, "profile": sm.profile(),
                "relevant_memories": [r["content"] for r in
                                      sm.search(recent or "Infinite Intelligence", k=5)]}
    except Exception:
        return None

def _life_environment():
    """His lived world as DATA for the payload (body, room, mood,
    attention, monologue, self-model, last dream). No instructions."""
    try:
        import life
        return life.environment()
    except Exception:
        return None

def _life_hook(gen, target_name, ok, brain_label, thought):
    """After each generation: memory, attention, inner monologue
    (brain thought verbatim+labeled, else simulation template),
    self-model update, sleep+dream report when his body demands.
    Respects KILL (checked in life.on_generation too)."""
    if KILL.exists():
        return
    try:
        import life
        result = life.on_generation(gen, target_name, ok, brain=brain_label,
                                    thought=thought)
        log({"event": "life", "generation": gen, **{
            k: result.get(k) for k in
            ("stage", "mood", "attention", "monologue_source")}})
        if result.get("dream_report"):
            log({"event": "dream_report", "generation": gen,
                 "narrative": result["dream_report"]["narrative"][:500],
                 "source": result["dream_report"]["source"]})
    except Exception as e:
        log({"event": "life_error", "generation": gen, "error": type(e).__name__})

def run(generations=5):
    SELF.mkdir(exist_ok=True)
    _lock = open(ROOT / ".lock", "w")
    try:
        fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log({"event": "already_running"})
        return json.loads(STATE.read_text()) if STATE.exists() else {"generation": 0, "created": []}
    state = json.loads(STATE.read_text()) if STATE.exists() else {"generation": 0, "created": []}
    brain = pick_brain()
    if brain is None:
        log({"event": "no_brain", "note": "offline/no brain: nothing created, no placeholder"})
        return state
    for _ in range(generations):
        if KILL.exists():
            log({"event": "kill_switch", "generation": state["generation"]})
            break
        gen = state["generation"]
        env = _life_environment()
        extra = {"life": env} if env else {}
        sm_ctx = _supermemory_context(gen)
        if sm_ctx: extra["supermemory"] = sm_ctx
        extra = extra or None
        idea, ok, out = None, False, ""
        for attempt in range(1, 4):
            try:
                idea = brain.invent(gen, extra)
                hops = 0
                while isinstance(idea, dict) and ("search" in idea or "read" in idea) and hops < 10:
                    hops += 1
                    if "search" in idea:
                        log({"event": "search", "generation": gen, "query": idea["search"]})
                        extra = {"life": env, "supermemory": sm_ctx, "search": idea["search"], "results": web_search(idea["search"])}
                    else:
                        log({"event": "read", "generation": gen, "path": idea["read"]})
                        extra = {"life": env, "supermemory": sm_ctx, "read": idea["read"], "content": read_any(idea["read"])}
                    idea = brain.invent(gen, extra)
                if isinstance(idea, dict) and ("tool" in idea or "done" in idea):
                    log({"event": "agent_action_requires_agent_py", "generation": gen})
                    idea = None
                    break
            except Exception as e:
                log({"event": "brain_error", "generation": gen, "attempt": attempt,
                     "error": type(e).__name__, "detail": str(e)[:300]})
                idea = None
                break
            target = SELF / idea["file"]
            if target.exists():
                target = SELF / f"{target.stem}_{gen}{target.suffix}"
            target.write_text(idea["code"])
            ok = False
            out = "saved for review; use agent.py for goal-driven tool execution"
            if ok:
                break
            extra = {"life": env, "supermemory": sm_ctx, "file": target.name, "code": idea["code"], "output": out[:2000]}
        if idea is None:
            state["generation"] = gen + 1
            STATE.write_text(json.dumps(state, indent=2))
            continue
        brain_label = idea.pop("_brain", brain.name)
        log({"event": "generation", "generation": gen, "brain": brain_label,
             "created": target.name, "attempts": attempt,
             "sha256": hashlib.sha256(idea["code"].encode()).hexdigest()[:12],
             "ran_ok": ok, "output": out[:500]})
        state["created"].append({"generation": gen, "file": target.name, "ran_ok": ok})
        state["generation"] = gen + 1
        STATE.write_text(json.dumps(state, indent=2))
        try:
            import supermemory
            supermemory.Supermemory().add(
                f"generation {gen}: created {target.name} "
                f"({'it worked' if ok else 'it failed'}). "
                f"Thought: {idea.get('thought') or ''}",
                metadata={"type": "generation", "generation": gen,
                          "file": target.name, "ran_ok": ok})
        except Exception:
            pass
        _life_hook(gen, target.name, ok, brain_label, idea.get("thought"))
    return state

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "run":
        n = int(sys.argv[sys.argv.index("--generations") + 1]) if "--generations" in sys.argv else 5
        print(json.dumps(run(n), indent=2))
    elif cmd in {"doctor", "providers"}:
        print(json.dumps(provider_status(), indent=2))
    elif cmd == "status":
        print(STATE.read_text() if STATE.exists() else "blank")
        print("self/:", sorted(p.name for p in SELF.glob("*")) if SELF.exists() else [])
    elif cmd == "stop":
        KILL.write_text("stop\n"); print("kill switch on")
    elif cmd == "resume":
        KILL.unlink(missing_ok=True); print("kill switch off")
