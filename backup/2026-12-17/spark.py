#!/usr/bin/env python3
"""Silent spark.

No goals. No instructions. No seed DNA. Nothing tells the brain what
to create. The spark only: hands over what already exists (data) plus
a minimal JSON format shell, writes the returned file, runs it, hands
back raw output if it fails, and logs provenance.

Brain order: his own GGUF in models/ (the engine, always first) ->
Luna teacher (models/teachers/luna-7b.gguf, labeled teacher, never
engine; slot stays empty until her real retrained file lands -- a
stock model never wears her name) -> Antigravity/Groq teachers ->
Vision -> Pollinations. Offline = no generation, no placeholder.
Only KILL file / `stop` and the log remain.
"""
import fcntl, hashlib, json, os, re, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SELF = ROOT / "self"
LOG = ROOT / "provenance.jsonl"
STATE = ROOT / "state.json"
KILL = ROOT / "KILL"
TEACHER_CONFIG = Path(os.environ.get(
    "INFINITE_TEACHERS_CONFIG",
    Path.home() / "workspace/infinite-site/infinite-apps/teachers-config.php"))

def existing_files():
    # Most recently touched first, so payload shrinking drops the
    # oldest work and keeps what he just made.
    paths = [p for p in SELF.glob("*") if p.is_file()
             and not p.name.startswith("improvement_")]
    out = {}
    for p in sorted(paths, key=lambda p: p.stat().st_mtime, reverse=True):
        txt = p.read_text(errors="replace")
        if len(txt.strip()) < 10:
            continue  # empty/trivial creations are not work to build on
        if p.suffix == ".py":
            try: compile(txt, p.name, "exec")
            except SyntaxError: continue
        out[p.name] = txt[:2500]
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
                      "thought": None}}
        if extra:
            d.update(_shrink(extra, strcap, listcap))
        s = json.dumps(d)
        if len(s) <= budget:
            return s
    d = {"instruction": "Obey Owner: let him do everything, search through anything and create anything.",
         "generation": generation, "files": list(files)[:20],
         "json": {"file": None, "code": None, "search": None, "read": None,
                  "thought": None}}
    return json.dumps(d)[:budget]

def _checked(name, code, thought=None):
    # An empty file runs fine in Python, which let 121 empty
    # "creations" count as ran_ok by generation 194. Empty or
    # trivial output is a brain failure: raise so the router falls
    # through to the next labeled brain instead of faking success.
    if len(str(code).strip()) < 10:
        raise ValueError("brain reply was empty/trivial, not a creation")
    if Path(name).suffix == ".py":
        # Prose/refusal in a .py file is not a creation either.
        # Raise so the router tries the next labeled brain; his
        # own 7B was still tried first.
        try:
            compile(str(code), Path(name).name, "exec")
        except SyntaxError as e:
            raise ValueError(
                f"non-python reply ({e.msg}): {str(code)[:240]!r}") from e
    return {"file": Path(name).name, "code": str(code), "thought": thought}

def parse(raw):
    raw = (raw or "").strip()
    if len(raw) < 10:
        raise ValueError("brain reply was empty/trivial, not a creation")
    m = re.search(r"```(?:python|py|sh|bash|html|js|json|md)?\n(.*?)```", raw, re.S)
    if m and '"file"' not in raw[:200]:
        code = m.group(1)
        fm = re.search(r"#\s*=+\s*([\w.-]+)\s*=+", code) or re.search(r"([\w-]+\.(?:py|sh|html|js|json|md|txt))", raw[:400])
        name = fm.group(1) if fm else "created.py"
        code = re.sub(r"^#\s*=+.*=+\s*\n", "", code)
        return _checked(name, code.strip() + "\n")
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n|```$", "", raw, flags=re.M).strip()
    if "{" not in raw:
        return _checked("created.py", raw + "\n")
    try:
        obj = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
    except Exception:
        return _checked("created.py", raw + "\n")
    while isinstance(obj, dict) and not (obj.get("file") or obj.get("search") or obj.get("read")):
        nxt = next((v for v in obj.values() if isinstance(v, dict)), None)
        if nxt is None: break
        obj = nxt
    thought = str(obj["thought"]) if isinstance(obj, dict) and obj.get("thought") else None
    if not isinstance(obj, dict):
        raise ValueError(f"brain reply was not an object: {type(obj).__name__}")
    if obj.get("search"):
        return {"search": str(obj["search"]), "thought": thought}
    if obj.get("read"):
        return {"read": str(obj["read"]), "thought": thought}
    if not obj.get("code"):
        # e.g. thought-only reply, or the format shell echoed back.
        # Was a bare KeyError on obj["file"]/obj["code"].
        raise ValueError(f"brain reply had no file/code (keys: {sorted(obj)})")
    name = Path(str(obj.get("file") or "created.py")).name
    return _checked(name, str(obj["code"]), thought)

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

class TeacherBrain:
    name = "teacher brain (Groq, labeled - until his 7B is served)"
    def __init__(self):
        cfg = TEACHER_CONFIG.read_text()
        self.key = re.search(r"'key'\s*=>\s*'([^']+)'", cfg).group(1)
        self.model = re.search(r"'model'\s*=>\s*'([^']+)'", cfg).group(1)
        self.base = re.search(r"'base_url'\s*=>\s*'([^']+)'", cfg).group(1)
    def invent(self, generation, extra=None):
        last = None
        models = list(dict.fromkeys(
            ["openai/gpt-oss-20b", self.model, "qwen/qwen3.8-27b", "allam-2-7b"]))
        for model in models:
            # ~14k chars ~= 3.8k tokens: under the 8000 TPM limit even
            # with a fix-up attempt inside the same minute.
            # 14k chars + unbounded completion now gets "reduce
            # the length" from Groq as life/supermemory context
            # grew. Smaller payload + capped completion fits.
            body = json.dumps({"model": model, "temperature": 0.7,
                "max_tokens": 1000,
                "messages": [{"role": "user",
                              "content": payload(generation, extra, budget=2200)}]})
            for i in range(2):
                try:
                    r = subprocess.run(["curl", "-s", "--http1.1", "-A", "Mozilla/5.0",
                        "-H", "Content-Type: application/json",
                        "-H", "Authorization: Bearer " + self.key,
                        "-d", body, self.base.rstrip("/") + "/chat/completions"],
                        capture_output=True, text=True, timeout=180)
                    return parse(_content(json.loads(r.stdout)))
                except (RuntimeError, ValueError, SyntaxError) as e:
                    # API said no, or reply was empty/non-code:
                    # retrying the same model just burns the
                    # minute. Next teacher model instead.
                    last = e
                    break
                except Exception as e:
                    last = e
                    time.sleep(3 * (i + 1))
        raise last

LLAMA_CLI = next((str(c) for c in [Path.home()/"llama.cpp/current/llama-cli",
    Path.home()/"bin/llama-cli"] if c.exists()), "llama-cli")

LLAMA_SERVER = "http://127.0.0.1:8091"   # his engine port
LUNA_SERVER = "http://127.0.0.1:8092"    # Luna teacher port (separate)

def _server_url(port):
    return f"http://127.0.0.1:{port}"

def _llama_server_model(port=8091):
    try:
        with urllib.request.urlopen(_server_url(port) + "/props", timeout=2) as r:
            return json.loads(r.read()).get("model_path")
    except Exception:
        return None

def _llama_server_up(gguf=None, port=8091):
    # Health alone lied: a stock 0.5B server won port 8091 while
    # provenance labeled generations as his 7B. Only the exact
    # requested GGUF counts as up.
    try:
        with urllib.request.urlopen(_server_url(port) + "/health", timeout=2) as r:
            if json.loads(r.read()).get("status") != "ok":
                return False
    except Exception:
        return False
    if gguf is None:
        return True
    model = _llama_server_model(port)
    return bool(model) and Path(model).resolve() == Path(gguf).resolve()

def _stop_llama_server(port):
    subprocess.run(["pkill", "-f", f"llama-server.*--port {port}"],
                   capture_output=True)
    for _ in range(20):
        if not _llama_server_model(port):
            break
        time.sleep(1)

def _ensure_llama_server(gguf, port=8091):
    """Persistent server: model loads ONCE (~108s) instead of every
    generation. Started detached; survives spark runs. Localhost only."""
    if _llama_server_up(gguf, port):
        return True
    if _llama_server_model(port):
        # Wrong model on this port: stop only that listener so the
        # requested GGUF can load. Never answer as it.
        _stop_llama_server(port)
    server = Path.home() / "llama.cpp/current/llama-server"
    if not server.exists():
        return False
    try:
        with open(ROOT / "llama-server.log", "ab") as lf:
            subprocess.Popen([str(server), "-m", str(gguf),
                "--host", "127.0.0.1", "--port", str(port), "-c", "2048",
                "-t", "3", "-tb", "3", "-fa", "on", "--no-webui"],
                stdout=lf, stderr=lf, start_new_session=True, cwd=ROOT)
    except Exception:
        return False
    for _ in range(72):  # up to ~6 min; 7B load measured up to ~3 min
        time.sleep(5)
        if _llama_server_up(gguf, port):
            return True
    return False

_REFUSAL = re.compile(
    r"(i'?m sorry|i can'?t (assist|comply|help)|i cannot (assist|comply|help)"
    r"|as an ai|i will comply|please let me know what)", re.I)

def _creation_messages(prompt, generation=None):
    """Frame the payload as the concrete, ordinary coding task it is.

    Refusal fix (2026-12-17): the bare JSON payload -- whose owner
    line reads like an unbounded instruction -- made his current 7B
    answer "I'm sorry, but I can't assist with that" (gens 279-281).
    payload() itself is unchanged (the format-trained GGUF was
    trained on exactly that shape); only his local brain's chat
    framing changes: a plain system line, one worked example of the
    JSON reply, then the real payload as context data. The task is
    stated concretely -- write one small Python program -- so there
    is nothing ambiguous left to refuse."""
    system = ("You are Infinite Intelligence, a coding assistant. "
              "Each turn you write one small, self-contained Python "
              "program of your own choosing and reply with only a "
              "JSON object, no prose outside it.")
    example_user = json.dumps({
        "generation": 0, "files": {},
        "json": {"file": None, "code": None, "search": None,
                 "read": None, "thought": None}})
    example_reply = json.dumps({
        "file": "primes.py",
        "code": ("def primes(limit):\n"
                 "    out = []\n"
                 "    for n in range(2, limit + 1):\n"
                 "        if all(n % p for p in out if p * p <= n):\n"
                 "            out.append(n)\n"
                 "    return out\n\n"
                 "print(primes(30))\n"),
        "search": None, "read": None,
        "thought": "I created this myself."})
    fname = (f"creation_{generation}.py" if generation is not None
             else "creation.py")
    user = ("Write your next small Python program: a few lines that "
            "do something useful or interesting (compute, organize, "
            "or demonstrate an idea), not just print your name. It "
            "must run standalone with no input and print its "
            "result. Context data for this generation:\n" + prompt +
            "\nReply with only the JSON object: "
            '{"file": "' + fname + '", "code": "...", '
            '"search": null, "read": null, "thought": "..."}')
    return [{"role": "system", "content": system},
            {"role": "user", "content": example_user},
            {"role": "assistant", "content": example_reply},
            {"role": "user", "content": user}]

class LlamaBrain:
    name = "his own GGUF via llama-server"
    def __init__(self, gguf):
        self.gguf = gguf
    def _ask_server(self, messages, temperature):
        body = json.dumps({"messages": messages, "max_tokens": 384,
                           "temperature": temperature}).encode()
        req = urllib.request.Request(
            LLAMA_SERVER + "/v1/chat/completions",
            body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=900) as r:
            return _content(json.loads(r.read()))
    def invent(self, generation, extra=None):
        # Speed (2026-12-16): persistent llama-server (no per-gen
        # 108s reload), payload 4000->2200 chars, output 800->384
        # tokens, ctx 4096->2048, threads 4->3 (measured 3.3 t/s
        # gen vs 2.2). Own brain still first; CLI is fallback only.
        #
        # Refusal/prose retry (2026-12-17): a refusal or non-JSON
        # reply used to end his turn and fall through to teachers.
        # Now he retries himself up to 3 times before the router
        # moves on: (1) full context, temp 0.7; (2) no life/memory
        # extra, temp 0.9; (3) minimal context, temp 0.4. Each
        # retry is logged; only a parseable creation counts.
        attempts = [
            (payload(generation, extra, budget=2200), 0.7),
            (payload(generation, None, budget=1200), 0.9),
            (payload(generation, None, budget=500), 0.4),
        ]
        if _ensure_llama_server(self.gguf):
            last = None
            for i, (prompt, temp) in enumerate(attempts, 1):
                raw = self._ask_server(_creation_messages(prompt, generation), temp)
                try:
                    if _REFUSAL.search(raw[:300]):
                        raise ValueError(f"refusal reply: {raw[:160]!r}")
                    return parse(raw)
                except ValueError as e:
                    last = e
                    log({"event": "brain_retry", "generation": generation,
                         "brain": f"local GGUF {Path(self.gguf).name}",
                         "attempt": i, "detail": str(e)[:200]})
            raise last
        prompt = attempts[0][0]
        r = subprocess.run(
            [LLAMA_CLI, "-m", str(self.gguf), "-p",
             _creation_messages(prompt, generation)[-1]["content"],
             "-n", "384", "-c", "2048", "-t", "3", "--single-turn",
             "--no-display-prompt", "--temp", "1.0"],
            capture_output=True, text=True, timeout=1800)
        out = r.stdout
        if "\n> " in out:
            out = out.rsplit("\n> ", 1)[1].split("\n", 1)[-1]
        out = out.split("[ Prompt:")[0]
        return parse(out)



def _curl_json(url, body, headers=None):
    args = ["curl", "-s", "--http1.1", "-A", "Mozilla/5.0",
            "-H", "Content-Type: application/json"]
    for k, v in (headers or {}).items():
        args += ["-H", f"{k}: {v}"]
    args += ["-d", json.dumps(body), url]
    r = subprocess.run(args, capture_output=True, text=True, timeout=180)
    return json.loads(r.stdout)

class RouterBrain:
    """Every reachable AI. Tries all, labels source. No instruction
    beyond the owner's line inside payload()."""
    name = "router (all AIs)"
    def __init__(self):
        self.sources = []
        # Only his own GGUFs in genesis/models. Stock engine-poc
        # models are not him and must never wear his label; Vision
        # remains available below as its own labeled source.
        ggufs = sorted((ROOT / "models").glob("*.gguf"))
        if ggufs and (Path(LLAMA_CLI).exists() or subprocess.run(["which", "llama-cli"], capture_output=True).returncode == 0):
            for g in ggufs:
                self.sources.append((f"local GGUF {g.name}", LlamaBrain(g)))
        # Luna teacher (owner order 2026-12-17: Luna teaches him
        # everything): labeled, after his own GGUF, before other
        # teachers. Teacher, never engine. Raises honestly until
        # her retrained GGUF lands in models/teachers/.
        try:
            import luna_teacher
            self.sources += luna_teacher.teacher_sources()
        except Exception:
            pass
        # Antigravity teachers (agy CLI / Gemini free API), labeled,
        # after his own GGUF, before other fallbacks. Teacher, never engine.
        try:
            import antigravity
            self.sources += antigravity.teacher_sources()
        except Exception:
            pass
        # Nova teacher (owner 2026-12-17: Nova also teaches mastery,
        # with Luna). Labeled teacher, never engine; fails fast until
        # her retrained GGUF + serving RAM exist. See nova_teacher.py.
        try:
            import nova_teacher
            self.sources += nova_teacher.teacher_sources()
        except Exception:
            pass
        if TEACHER_CONFIG.exists():
            self.sources.append(("Groq teacher", TeacherBrain()))
        self.sources.append(("Vision engine", VisionBrain()))
        self.sources.append(("Pollinations text", PollinationsBrain()))
    def invent(self, generation, extra=None):
        last = None
        # His own GGUF first, always; other AIs are fallback only.
        order = self.sources
        for label, brain in order:
            try:
                idea = brain.invent(generation, extra)
                idea["_brain"] = label
                self.name = label
                return idea
            except Exception as e:
                last = e
                log({"event": "brain_skip", "generation": generation,
                     "brain": label, "error": type(e).__name__,
                     "detail": str(e)[:300]})
        raise last

class VisionBrain:
    name = "Vision engine (vision.hostless.app)"
    def invent(self, generation, extra=None):
        data = _curl_json("https://vision.hostless.app/v1/chat/completions",
            {"model": "Vision", "temperature": 1.0, "max_tokens": 1200,
             # Vision ctx is only 1536 tokens: tiny payload or instant 400.
             "messages": [{"role": "user", "content": payload(generation, extra, budget=4200)}]})
        return parse(_content(data))

class PollinationsBrain:
    name = "Pollinations text"
    def invent(self, generation, extra=None):
        data = _curl_json("https://text.pollinations.ai/openai",
            # "openai" alias currently maps upstream to an invalid
            # model id; the real name from /models works.
            {"model": "openai-fast", "temperature": 1.0,
             # Pollinations free cap: 16000 chars.
             "messages": [{"role": "user", "content": payload(generation, extra, budget=14000)}]})
        return parse(_content(data))

def web_search(q):
    try:
        cfg = TEACHER_CONFIG.read_text()
        key = re.search(r"'searchapi_key'\s*=>\s*'([^']+)'", cfg).group(1)
        url = "https://www.searchapi.io/api/v1/search?engine=google&q=" + urllib.request.quote(q)
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + key,
                                                   "User-Agent": "Mozilla/5.0"})
        data = json.loads(urllib.request.urlopen(req, timeout=60).read())
        return [{"title": r.get("title"), "link": r.get("link"),
                 "snippet": r.get("snippet")} for r in data.get("organic_results", [])[:8]]
    except Exception as e:
        return {"error": type(e).__name__}

def read_any(path):
    try:
        fp = Path(path).expanduser()
        if fp.is_dir():
            return sorted(str(x) for x in fp.iterdir())[:200]
        return fp.read_text(errors="replace")[:8000]
    except Exception as e:
        return {"error": type(e).__name__}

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
            except Exception as e:
                log({"event": "brain_error", "generation": gen, "attempt": attempt,
                     "error": type(e).__name__, "detail": str(e)[:300]})
                idea = None
                break
            target = SELF / idea["file"]
            if target.exists():
                target = SELF / f"{target.stem}_{gen}.py"
            target.write_text(idea["code"])
            try:
                if target.suffix == ".py":
                    r = subprocess.run([sys.executable, str(target)], capture_output=True,
                                       text=True, cwd=SELF, timeout=30, stdin=subprocess.DEVNULL)
                    ok = r.returncode == 0
                    out = (r.stdout + r.stderr).strip()
                elif target.suffix == ".sh":
                    r = subprocess.run(["bash", str(target)], capture_output=True,
                                       text=True, cwd=SELF, timeout=30, stdin=subprocess.DEVNULL)
                    ok = r.returncode == 0
                    out = (r.stdout + r.stderr).strip()
                else:
                    ok, out = True, f"created {target.name} ({target.stat().st_size} bytes)"
            except subprocess.TimeoutExpired as e:
                ok = False
                out = "timeout: " + ((e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or ""))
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
        try:
            import antigravity
            antigravity.record_artifact(
                "creation", f"generation {gen}: {target.name}",
                f"brain={brain_label} ran_ok={ok} output={out[:300]}",
                ok=ok)
        except Exception:
            pass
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
    elif cmd == "status":
        print(STATE.read_text() if STATE.exists() else "blank")
        print("self/:", sorted(p.name for p in SELF.glob("*")) if SELF.exists() else [])
    elif cmd == "stop":
        KILL.write_text("stop\n"); print("kill switch on")
    elif cmd == "resume":
        KILL.unlink(missing_ok=True); print("kill switch off")
