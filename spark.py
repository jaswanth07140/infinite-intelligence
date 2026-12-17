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
import fcntl, hashlib, ipaddress, json, os, re, shutil, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path
import urllib.parse
import ii_storage

ROOT = Path(__file__).resolve().parent
SELF = ii_storage.private_directory("self", area="data", legacy=ROOT / "self")
LOG = ii_storage.private_file("provenance.jsonl", area="state", legacy=ROOT / "provenance.jsonl")
STATE = ii_storage.private_file("state.json", area="state", legacy=ROOT / "state.json")
KILL = ii_storage.private_file("KILL", area="state", legacy=ROOT / "KILL")
TEACHER_CONFIG = Path(os.environ.get(
    "INFINITE_TEACHERS_CONFIG",
    Path.home() / "workspace/infinite-site/infinite-apps/teachers-config.php"))

SENSITIVE_PATH_MARKERS = {
    ".ssh", ".aws", ".gnupg", ".azure", ".kube", ".netrc", ".npmrc",
    ".pypirc", "credentials", "secrets",
}
SENSITIVE_NAME_MARKERS = (
    "password", "passwd", "secret", "credential", "private_key",
    "private-key", "access_token", "access-token", "api_key", "api-key",
    "gemini-key", "id_rsa", "id_ed25519",
)


def _is_sensitive_path(path):
    candidate = Path(path).expanduser().resolve()
    parts = {part.casefold() for part in candidate.parts}
    name = candidate.name.casefold()
    if parts & SENSITIVE_PATH_MARKERS:
        return True
    if name == ".env" or name.startswith(".env."):
        return True
    return any(marker in name for marker in SENSITIVE_NAME_MARKERS)


def _sensitive_reads_allowed():
    return os.environ.get("II_ALLOW_SENSITIVE_READS", "").strip() == "1"


def existing_files():
    # Most recently touched first, so payload shrinking drops the
    # oldest work and keeps what he just made. Never follow symlinks,
    # read oversized files, or add likely credential material to prompts.
    paths = []
    if not SELF.is_dir():
        return {}
    for path in SELF.glob("*"):
        try:
            if path.is_symlink() or not path.is_file():
                continue
            if path.name.startswith("improvement_"):
                continue
            if not _sensitive_reads_allowed() and _is_sensitive_path(path):
                continue
            if path.stat().st_size > 200_000:
                continue
            paths.append(path)
        except OSError:
            continue
    out = {}
    for path in sorted(paths, key=lambda item: item.stat().st_mtime, reverse=True):
        try:
            txt = path.read_text(errors="replace")
        except OSError:
            continue
        if len(txt.strip()) < 10:
            continue
        if path.suffix == ".py":
            try:
                compile(txt, path.name, "exec")
            except SyntaxError:
                continue
        out[path.name] = txt[:2500]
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

def _is_agent_request(extra):
    return isinstance(extra, dict) and bool(extra.get("agent_goal"))


def parse(raw, strict=False):
    """Parse model output; goal-driven agent calls require structured actions."""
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
                    data = _curl_json(
                        self.base.rstrip("/") + "/chat/completions", json.loads(body),
                        headers={"Authorization": "Bearer " + self.key})
                    return parse(_content(data), strict=_is_agent_request(extra))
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

LLAMA_SERVER = "http://127.0.0.1:8091"

def _llama_server_model():
    try:
        with urllib.request.urlopen(LLAMA_SERVER + "/props", timeout=2) as r:
            return json.loads(r.read()).get("model_path")
    except Exception:
        return None

def _llama_server_up(gguf=None):
    # Health alone lied: a stock 0.5B server won port 8091 while
    # provenance labeled generations as his 7B. Only the exact
    # requested GGUF counts as up.
    try:
        with urllib.request.urlopen(LLAMA_SERVER + "/health", timeout=2) as r:
            if json.loads(r.read()).get("status") != "ok":
                return False
    except Exception:
        return False
    if gguf is None:
        return True
    model = _llama_server_model()
    return bool(model) and Path(model).resolve() == Path(gguf).resolve()

def _ensure_llama_server(gguf):
    """Persistent server: model loads ONCE (~108s) instead of every
    generation. Started detached; survives spark runs. Localhost only."""
    if _llama_server_up(gguf):
        return True
    if _llama_server_model():
        # Wrong model on the genesis port: stop only that listener
        # so the requested GGUF can load. Never answer as it.
        subprocess.run(["pkill", "-f", "llama-server.*--port 8091"],
                       capture_output=True)
        for _ in range(20):
            if not _llama_server_model():
                break
            time.sleep(1)
    server = Path.home() / "llama.cpp/current/llama-server"
    if not server.exists():
        return False
    try:
        with open(ii_storage.state_dir() / "llama-server.log", "ab") as lf:
            subprocess.Popen([str(server), "-m", str(gguf),
                "--host", "127.0.0.1", "--port", "8091", "-c", "2048",
                "-t", "3", "-tb", "3", "-fa", "on", "--no-webui"],
                stdout=lf, stderr=lf, start_new_session=True, cwd=ROOT)
    except Exception:
        return False
    for _ in range(72):  # up to ~6 min; 7B load measured up to ~3 min
        time.sleep(5)
        if _llama_server_up(gguf):
            return True
    return False

class LlamaBrain:
    name = "his own GGUF via llama-server"
    def __init__(self, gguf):
        self.gguf = gguf
    def invent(self, generation, extra=None):
        # Speed (2026-12-16): persistent llama-server (no per-gen
        # 108s reload), payload 4000->2200 chars, output 800->384
        # tokens, ctx 4096->2048, threads 4->3 (measured 3.3 t/s
        # gen vs 2.2). Own brain still first; CLI is fallback only.
        prompt = payload(generation, extra, budget=2200)
        if _ensure_llama_server(self.gguf):
            # Chat endpoint, same payload as the user message. Raw
            # /completion treated the complete JSON payload as a
            # document to close, returning "}" or nothing.
            body = json.dumps({"messages": [{"role": "user",
                "content": prompt}], "max_tokens": 384,
                "temperature": 0.7}).encode()
            req = urllib.request.Request(
                LLAMA_SERVER + "/v1/chat/completions",
                body, {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=900) as r:
                return parse(_content(json.loads(r.read())), strict=_is_agent_request(extra))
        r = subprocess.run(
            [LLAMA_CLI, "-m", str(self.gguf), "-p", prompt,
             "-n", "384", "-c", "2048", "-t", "3", "--single-turn",
             "--no-display-prompt", "--temp", "1.0"],
            capture_output=True, text=True, timeout=1800)
        out = r.stdout
        if "\n> " in out:
            out = out.rsplit("\n> ", 1)[1].split("\n", 1)[-1]
        out = out.split("[ Prompt:")[0]
        return parse(out, strict=_is_agent_request(extra))



def _curl_json(url, body, headers=None):
    """POST JSON without exposing authorization headers in process arguments."""
    request_headers = {"Content-Type": "application/json",
                       "User-Agent": "InfiniteIntelligence/1.0"}
    request_headers.update(headers or {})
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers=request_headers, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as response:
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise RuntimeError("provider response exceeded 2 MB")
        return json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read(2000).decode("utf-8", "replace")
        raise RuntimeError(f"provider HTTP {exc.code}: {detail[:500]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"provider connection failed: {type(exc.reason).__name__}") from exc

class RouterBrain:
    """Ordered AI-provider router with per-provider exponential cooldowns."""
    name = "router (all AIs)"

    def __init__(self):
        self.sources = []
        self.failures = {}
        self.retry_after = {}
        self.last_latency = {}
        ggufs = sorted((ROOT / "models").glob("*.gguf"))
        llama_available = Path(LLAMA_CLI).exists()
        if not llama_available:
            try:
                llama_available = subprocess.run(
                    ["which", "llama-cli"], capture_output=True, timeout=5
                ).returncode == 0
            except Exception:
                llama_available = False
        if ggufs and llama_available:
            for model_path in ggufs:
                self.sources.append((f"local GGUF {model_path.name}", LlamaBrain(model_path)))
        try:
            import antigravity
            self.sources += antigravity.teacher_sources()
        except Exception as exc:
            self._config_skip("Antigravity teachers", exc)
        if TEACHER_CONFIG.exists():
            try:
                self.sources.append(("Groq teacher", TeacherBrain()))
            except Exception as exc:
                self._config_skip("Groq teacher", exc)
        self.sources.append(("Vision engine", VisionBrain()))
        self.sources.append(("Pollinations text", PollinationsBrain()))

    @staticmethod
    def _config_skip(label, error):
        try:
            log({"event": "brain_config_skip", "brain": label,
                 "error": type(error).__name__, "detail": str(error)[:200]})
        except Exception:
            pass

    @property
    def provider_count(self):
        return len(self.sources)

    @property
    def provider_names(self):
        return [label for label, _brain in self.sources]

    def health_snapshot(self):
        now = time.monotonic()
        return {
            label: {
                "consecutive_failures": self.failures.get(label, 0),
                "cooldown_seconds": max(0.0, round(self.retry_after.get(label, 0) - now, 2)),
                "last_latency_seconds": self.last_latency.get(label),
            }
            for label, _brain in self.sources
        }

    def invent(self, generation, extra=None):
        if not self.sources:
            raise RuntimeError("no AI provider is configured")
        now = time.monotonic()
        ordered_sources = self.sources
        if isinstance(extra, dict) and isinstance(extra.get("agent_provider_index"), int):
            # Team roles can start from different configured providers, then
            # fall back through the remaining router in its normal order.
            offset = extra["agent_provider_index"] % max(1, len(self.sources))
            ordered_sources = self.sources[offset:] + self.sources[:offset]
        available = [(label, brain) for label, brain in ordered_sources
                     if self.retry_after.get(label, 0) <= now]
        if not available:
            # If every provider is cooling, probe the earliest recovery
            # candidate rather than deadlocking the task permanently.
            available = [min(self.sources,
                             key=lambda item: self.retry_after.get(item[0], 0))]
        last = None
        for label, brain in available:
            started = time.monotonic()
            try:
                idea = brain.invent(generation, extra)
                if not isinstance(idea, dict):
                    raise TypeError("provider returned a non-object response")
                idea["_brain"] = label
                self.name = label
                self.failures[label] = 0
                self.retry_after[label] = 0
                self.last_latency[label] = round(time.monotonic() - started, 3)
                return idea
            except Exception as exc:
                last = exc
                count = self.failures.get(label, 0) + 1
                self.failures[label] = count
                cooldown = min(300, 5 * (2 ** min(count - 1, 6)))
                self.retry_after[label] = time.monotonic() + cooldown
                self.last_latency[label] = round(time.monotonic() - started, 3)
                log({"event": "brain_skip", "generation": generation,
                     "brain": label, "error": type(exc).__name__,
                     "cooldown_seconds": cooldown, "detail": str(exc)[:300]})
        raise last or RuntimeError("all AI providers failed")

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

def normalize_search_results(results, limit=8):
    """Keep bounded, deduplicated HTTP(S) sources with stable citation IDs.

    Search snippets are leads, not verified facts. Fetch and inspect a source
    before relying on it for consequential claims.
    """
    if not isinstance(results, list):
        return []
    normalized, seen = [], set()
    for item in results:
        if not isinstance(item, dict):
            continue
        raw_url = item.get("link") or item.get("url")
        if not isinstance(raw_url, str) or len(raw_url) > 8192:
            continue
        try:
            parsed = urllib.parse.urlsplit(raw_url.strip())
            scheme = parsed.scheme.lower()
            if scheme not in {"http", "https"} or not parsed.hostname:
                continue
            if parsed.username is not None or parsed.password is not None:
                continue
            host = parsed.hostname.encode("idna").decode("ascii").lower().rstrip(".")
            if not host or host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".lan")):
                continue
            try:
                if not ipaddress.ip_address(host).is_global:
                    continue
            except ValueError:
                pass
            port = parsed.port
            if port is not None and not 1 <= port <= 65535:
                continue
            netloc = f"[{host}]" if ":" in host else host
            if port is not None:
                netloc += f":{port}"
            url = urllib.parse.urlunsplit((scheme, netloc, parsed.path or "/", parsed.query, ""))
        except (UnicodeError, ValueError):
            continue
        if url in seen:
            continue
        seen.add(url)
        normalized.append({
            "source_id": "SRC-" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:12],
            "title": str(item.get("title") or host)[:300],
            "link": url,
            "host": host,
            "snippet": str(item.get("snippet") or "")[:1200],
            "evidence_status": "search_snippet_unverified",
        })
        if len(normalized) >= max(1, min(int(limit), 8)):
            break
    return normalized


def web_search(q):
    """Return bounded search leads with stable IDs; snippets are not verified."""
    try:
        if not isinstance(q, str) or not q.strip():
            raise ValueError("query must be non-empty text")
        if len(q) > 4000:
            raise ValueError("query exceeds 4000 characters")
        cfg = TEACHER_CONFIG.read_text()
        match = re.search(r"'searchapi_key'\s*=>\s*'([^']+)'", cfg)
        if not match:
            raise RuntimeError("search provider credential is not configured")
        key = match.group(1)
        url = "https://www.searchapi.io/api/v1/search?engine=google&q=" + urllib.parse.quote(q, safe="")
        req = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + key,
            "User-Agent": "InfiniteIntelligence/1.0",
            "Accept": "application/json",
        })
        with urllib.request.urlopen(req, timeout=20) as response:
            raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError("search response exceeded 1 MB")
        data = json.loads(raw)
        return normalize_search_results(data.get("organic_results", []))
    except Exception as e:
        return {"error": type(e).__name__, "detail": str(e)[:180]}

def read_any(path):
    try:
        fp = Path(path).expanduser().resolve()
        if not _sensitive_reads_allowed() and _is_sensitive_path(fp):
            raise PermissionError(
                "reading likely credential files is disabled; set "
                "II_ALLOW_SENSITIVE_READS=1 only when you intend to share them"
            )
        if fp.is_dir():
            entries = []
            for child in sorted(fp.iterdir(), key=lambda item: item.name.casefold()):
                try:
                    if child.is_symlink():
                        continue
                    if not _sensitive_reads_allowed() and _is_sensitive_path(child):
                        continue
                    entries.append(str(child))
                    if len(entries) >= 200:
                        break
                except OSError:
                    continue
            return entries
        if fp.stat().st_size > 1_000_000:
            raise ValueError("file is larger than the 1 MB read limit")
        return fp.read_text(errors="replace")[:8000]
    except Exception as exc:
        return {"error": type(exc).__name__, "detail": str(exc)[:240]}

def doctor():
    """Inspect local provider setup without network calls or revealing secrets."""
    report = {
        "checks_are_static_only": True,
        "providers": {},
        "local_models": [],
        "runtime": {},
        "notes": [
            "This command does not contact hosted providers.",
            "Configured credentials do not prove that a provider is reachable or that a model is available.",
        ],
    }
    config_status = {"file_present": TEACHER_CONFIG.is_file()}
    if TEACHER_CONFIG.is_file():
        try:
            cfg = TEACHER_CONFIG.read_text(errors="replace")
            for field in ("key", "model", "base_url", "searchapi_key"):
                config_status[field + "_present"] = bool(
                    re.search(r"['\"]" + re.escape(field) + r"['\"]\s*=>\s*['\"][^'\"]+['\"]", cfg)
                )
            config_status["parseable_text"] = True
        except OSError as exc:
            config_status["parseable_text"] = False
            config_status["error"] = type(exc).__name__
    else:
        config_status.update({
            "key_present": False, "model_present": False,
            "base_url_present": False, "searchapi_key_present": False,
        })
    report["providers"]["teacher_config"] = config_status

    report["providers"]["gemini_key_slot_present"] = bool(
        os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    )
    try:
        import antigravity
        report["providers"]["gemini_key_slot_present"] = (
            report["providers"]["gemini_key_slot_present"] or bool(antigravity.gemini_key())
        )
        report["providers"]["antigravity_cli_present"] = bool(antigravity.AGY)
    except Exception:
        report["providers"]["antigravity_cli_present"] = False

    model_dir = ROOT / "models"
    if model_dir.is_dir():
        report["local_models"] = [
            {"name": p.name, "bytes": p.stat().st_size}
            for p in sorted(model_dir.glob("*.gguf")) if p.is_file() and not p.is_symlink()
        ]
    llama = Path(LLAMA_CLI).expanduser()
    report["runtime"]["llama_cli_available"] = llama.is_file() or bool(shutil.which("llama-cli"))
    report["runtime"]["python"] = sys.version.split()[0]
    report["runtime"]["data_directory"] = str(ii_storage.data_dir())
    report["runtime"]["state_directory"] = str(ii_storage.state_dir())
    report["providers"]["vision_fallback_in_router"] = True
    report["providers"]["pollinations_fallback_in_router"] = True
    return report


def doctor():
    """Inspect local provider setup without network calls or revealing secrets."""
    report = {
        "checks_are_static_only": True,
        "providers": {},
        "local_models": [],
        "runtime": {},
        "notes": [
            "This command does not contact hosted providers.",
            "Configured credentials do not prove that a provider is reachable or that a model is available.",
        ],
    }
    config_status = {"file_present": TEACHER_CONFIG.is_file()}
    if TEACHER_CONFIG.is_file():
        try:
            cfg = TEACHER_CONFIG.read_text(errors="replace")
            for field in ("key", "model", "base_url", "searchapi_key"):
                config_status[field + "_present"] = bool(
                    re.search(r"['\"]" + re.escape(field) + r"['\"]\s*=>\s*['\"][^'\"]+['\"]", cfg)
                )
            config_status["parseable_text"] = True
        except OSError as exc:
            config_status["parseable_text"] = False
            config_status["error"] = type(exc).__name__
    else:
        config_status.update({
            "key_present": False, "model_present": False,
            "base_url_present": False, "searchapi_key_present": False,
        })
    report["providers"]["teacher_config"] = config_status

    report["providers"]["gemini_key_slot_present"] = bool(
        os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    )
    try:
        import antigravity
        report["providers"]["gemini_key_slot_present"] = (
            report["providers"]["gemini_key_slot_present"] or bool(antigravity.gemini_key())
        )
        report["providers"]["antigravity_cli_present"] = bool(antigravity.AGY)
    except Exception:
        report["providers"]["antigravity_cli_present"] = False

    model_dir = ROOT / "models"
    if model_dir.is_dir():
        report["local_models"] = [
            {"name": p.name, "bytes": p.stat().st_size}
            for p in sorted(model_dir.glob("*.gguf")) if p.is_file() and not p.is_symlink()
        ]
    llama = Path(LLAMA_CLI).expanduser()
    report["runtime"]["llama_cli_available"] = llama.is_file() or bool(shutil.which("llama-cli"))
    report["runtime"]["python"] = sys.version.split()[0]
    report["runtime"]["data_directory"] = str(ii_storage.data_dir())
    report["runtime"]["state_directory"] = str(ii_storage.state_dir())
    report["providers"]["vision_fallback_in_router"] = True
    report["providers"]["pollinations_fallback_in_router"] = True
    return report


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

def generated_execution_enabled() -> bool:
    """Whether generated Python/shell files may be executed by the legacy loop."""
    return os.environ.get("II_EXECUTE_GENERATED", "").strip() == "1"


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
    _lock = open(ii_storage.state_dir() / ".spark.lock", "w")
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
            ii_storage.atomic_write_text(target, idea["code"])
            executed = False
            execute_generated = generated_execution_enabled()
            try:
                if target.suffix in {".py", ".sh"} and not execute_generated:
                    ok = True
                    out = ("saved without execution; set II_EXECUTE_GENERATED=1 "
                           "only in a disposable low-privilege environment")
                elif target.suffix == ".py":
                    executed = True
                    r = subprocess.run([sys.executable, "-I", str(target)], capture_output=True,
                                       text=True, cwd=SELF, timeout=30, stdin=subprocess.DEVNULL)
                    ok = r.returncode == 0
                    out = (r.stdout + r.stderr).strip()
                elif target.suffix == ".sh":
                    executed = True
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
            ii_storage.atomic_write_text(STATE, json.dumps(state, indent=2))
            continue
        brain_label = idea.pop("_brain", brain.name)
        verified = bool(ok and (executed or target.suffix not in {".py", ".sh"}))
        log({"event": "generation", "generation": gen, "brain": brain_label,
             "created": target.name, "attempts": attempt,
             "sha256": hashlib.sha256(idea["code"].encode()).hexdigest()[:12],
             "ran_ok": verified, "executed": executed, "output": out[:500]})
        try:
            import antigravity
            antigravity.record_artifact(
                "creation", f"generation {gen}: {target.name}",
                f"brain={brain_label} ran_ok={ok} output={out[:300]}",
                ok=verified)
        except Exception:
            pass
        state["created"].append({"generation": gen, "file": target.name,
                                 "ran_ok": verified, "executed": executed})
        state["generation"] = gen + 1
        ii_storage.atomic_write_text(STATE, json.dumps(state, indent=2))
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
        _life_hook(gen, target.name, verified, brain_label, idea.get("thought"))
    return state

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "run":
        n = int(sys.argv[sys.argv.index("--generations") + 1]) if "--generations" in sys.argv else 5
        print(json.dumps(run(n), indent=2))
    elif cmd == "status":
        print(STATE.read_text() if STATE.exists() else "blank")
        print("self/:", sorted(p.name for p in SELF.glob("*")) if SELF.exists() else [])
    elif cmd == "doctor":
        print(json.dumps(doctor(), indent=2))
    elif cmd == "stop":
        KILL.write_text("stop\n"); print("kill switch on")
    elif cmd == "resume":
        KILL.unlink(missing_ok=True); print("kill switch off")
