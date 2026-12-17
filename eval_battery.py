#!/usr/bin/env python3
"""Eval battery for Infinite Intelligence: 12 short, checkable questions.

Same shape as the held-out benchmark (12 items, x/12 score) but fresh
questions -- see eval_questions.json. Do not train on them if they are
to stay a clean measure.

Brains:
  gguf    his own infinite-code-7b.gguf via llama-cli, single-turn,
          small -n per question (generation is ~2.2 t/s on this VM,
          so a full run is minutes, not seconds; prompts stay short)
  groq    Groq teacher (labeled teacher, never the engine). Key/model/
          base_url read from teachers-config.php exactly like
          spark.py TeacherBrain; the key is never printed or logged
          and is passed to curl via stdin config, not argv.
  vision  Vision engine, vision.hostless.app, model "Vision"
          (same endpoint as spark.py VisionBrain).
  all     gguf, then groq, then vision.

Usage:
  python3 eval_battery.py --brain gguf|groq|vision|all
  python3 eval_battery.py --dry-run     # scorer unit check, no brain calls
  python3 eval_battery.py --brain groq --limit 3
  python3 eval_battery.py --brain gguf --only math-percent,code-fix-add

Results append to private eval_results.jsonl (one JSON object per item,
with run_id, brain, pass/fail/skip, latency, and answer); --overwrite starts
it fresh. Live summaries include category accuracy and a separate skip count.

Temperature defaults to 0 for repeatability (spark.py generates at 1.0;
eval is measurement, not generation). Code items are skipped unless
--allow-code-execution is explicitly supplied. Opt-in execution uses a
subprocess timeout but is NOT a security sandbox; use a disposable
low-privilege VM/container and only providers you trust.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
import time
from datetime import datetime, timezone
from pathlib import Path
import ii_storage

ROOT = Path(__file__).resolve().parent
QUESTIONS_PATH = ROOT / "eval_questions.json"
RESULTS_PATH = ii_storage.private_file(
    "eval_results.jsonl", area="state", legacy=ROOT / "eval_results.jsonl"
)
GGUF_PATH = ROOT / "models" / "infinite-code-7b.gguf"
LLAMA_CLI = next((str(c) for c in [Path.home() / "llama.cpp/current/llama-cli",
                                   Path.home() / "bin/llama-cli"] if c.exists()),
                 "llama-cli")
TEACHER_CONFIG = Path(os.environ.get(
    "INFINITE_TEACHERS_CONFIG",
    Path.home() / "workspace/infinite-site/infinite-apps/teachers-config.php"))
VISION_URL = "https://vision.hostless.app/v1/chat/completions"


# ---------------------------------------------------------------- scoring
def clean_answer(raw):
    """Strip <think> blocks and surrounding whitespace for scoring."""
    text = re.sub(r"<think>.*?</think>", "", raw or "", flags=re.S | re.I)
    return text.strip()


def extract_code(answer):
    """Fenced code block if present, else from the first def/import line."""
    m = re.search(r"```(?:python|py)?\n(.*?)```", answer, re.S)
    if m:
        return m.group(1).strip()
    lines = answer.splitlines()
    for i, line in enumerate(lines):
        if re.match(r"\s*(def |import |from )", line):
            return "\n".join(lines[i:]).strip()
    return answer.strip()


def score_code_test(answer, check, allow_execution=False):
    if not allow_execution:
        return None, ("skipped: model code execution is disabled; use "
                      "--allow-code-execution only in a disposable low-privilege environment")
    code = extract_code(answer)
    if not code:
        return False, "no code in answer"
    program = code + "\n\n" + check["test_code"]
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "candidate.py"
        path.write_text(program)
        try:
            r = subprocess.run([sys.executable, "-I", str(path)],
                               capture_output=True, text=True, timeout=5, cwd=td)
        except subprocess.TimeoutExpired:
            return False, "code timed out (5s)"
    if r.returncode == 0:
        return True, "code tests passed"
    tail = (r.stderr or r.stdout).strip().splitlines()
    return False, "code failed: " + (tail[-1][:200] if tail else f"exit {r.returncode}")


def score(answer, check, allow_code_execution=False):
    """Return (passed, detail). Code execution is opt-in and isolated by the caller."""
    kind = check["type"]
    if kind == "code_test":
        return score_code_test(answer, check, allow_execution=allow_code_execution)
    if kind == "numeric":
        nums = re.findall(r"-?\d+(?:\.\d+)?", answer.replace(",", ""))
        if not nums:
            return False, "no number in answer"
        got = float(nums[-1])  # last number: the stated answer, not working
        ok = abs(got - float(check["value"])) < 1e-9
        return ok, f"last number {nums[-1]} vs expected {check['value']}"
    if kind == "contains_any":
        flags = 0 if check.get("case_sensitive") else re.I
        for value in check["values"]:
            pattern = re.escape(value)
            if check.get("word_boundary"):
                pattern = r"\b" + pattern + r"\b"
            if re.search(pattern, answer, flags):
                return True, f"contains {value!r}"
        return False, f"missing any of {check['values']}"
    if kind == "exact":
        got = answer.strip().strip("`").strip()
        want = check["value"]
        ok = got == want if check.get("case_sensitive") else got.lower() == want.lower()
        return ok, f"exact match" if ok else f"got {got[:80]!r}, want {want!r}"
    if kind == "word_count":
        words = re.findall(r"[A-Za-z0-9']+", answer)
        ok = len(words) == int(check["value"])
        return ok, f"{len(words)} words vs expected {check['value']}"
    if kind == "regex":
        ok = re.search(check["pattern"], answer, re.I | re.S) is not None
        return ok, f"regex {check['pattern']!r} {'matched' if ok else 'no match'}"
    raise ValueError(f"unknown check type: {kind}")


# ----------------------------------------------------------------- brains
def _content(data):
    """Message text from an OpenAI-shaped reply (mirrors spark.py)."""
    choices = data.get("choices") if isinstance(data, dict) else None
    if not choices:
        err = data.get("error") if isinstance(data, dict) else None
        msg = err.get("message") if isinstance(err, dict) else err
        raise RuntimeError(f"api error: {msg or str(data)[:200]}"[:300])
    content = (choices[0].get("message") or {}).get("content")
    if not content:
        raise RuntimeError(f"api reply had no content: {str(data)[:200]}")
    return content


def _curl_json(url, body, timeout, auth_key=None):
    """POST JSON via curl like spark.py. The auth key goes through
    curl's stdin config (-K -) so it never appears in argv or logs."""
    args = ["curl", "-s", "--http1.1", "-A", "Mozilla/5.0",
            "-H", "Content-Type: application/json",
            "-d", json.dumps(body), url]
    stdin = None
    if auth_key:
        args[1:1] = ["-K", "-"]
        escaped = auth_key.replace("\\", "\\\\").replace('"', '\\"')
        stdin = f'header = "Authorization: Bearer {escaped}"\n'
    r = subprocess.run(args, input=stdin, capture_output=True, text=True,
                       timeout=timeout)
    if not r.stdout.strip():
        raise RuntimeError(f"empty reply from {url} (curl exit {r.returncode})")
    return json.loads(r.stdout)


class GroqBrain:
    label = "groq"
    # The config model is capped at 10 requests/minute: 12 unpaced
    # questions trip a 429 on items 11-12 (seen live 2026-12-16).
    # Pace calls and, if a 429 still lands, wait the interval the
    # API itself names and retry that item (never retry a wrong
    # answer -- only rate limits).
    pace = 6.5

    def __init__(self, model_override=None):
        cfg = TEACHER_CONFIG.read_text()
        self.key = re.search(r"'key'\s*=>\s*'([^']+)'", cfg).group(1)
        self.model = model_override or \
            re.search(r"'model'\s*=>\s*'([^']+)'", cfg).group(1)
        self.base = re.search(r"'base_url'\s*=>\s*'([^']+)'", cfg).group(1)

    def ask(self, prompt, max_tokens, temperature, timeout):
        body = {"model": self.model, "temperature": temperature,
                "max_tokens": max(max_tokens, 256),  # room for reasoning
                "reasoning_effort": "low",
                "messages": [{"role": "user", "content": prompt}]}
        for attempt in range(4):
            try:
                data = _curl_json(self.base.rstrip("/") + "/chat/completions",
                                  body, timeout, auth_key=self.key)
                return _content(data)
            except RuntimeError as e:
                msg = str(e)
                if "Rate limit" not in msg and "429" not in msg:
                    raise
                if attempt == 3:
                    raise
                m = re.search(r"try again in ([\d.]+)s", msg)
                time.sleep(min(float(m.group(1)) + 1 if m else 15, 65))


class VisionBrain:
    label = "vision"
    model = "Vision"
    pace = 0.0

    def ask(self, prompt, max_tokens, temperature, timeout):
        # Vision ctx is only 1536 tokens; prompts here are tiny.
        body = {"model": self.model, "temperature": temperature,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}]}
        return _content(_curl_json(VISION_URL, body, timeout))


class GgufBrain:
    label = "gguf"
    pace = 0.0

    def __init__(self, gguf, llama_cli, threads):
        self.gguf = Path(gguf)
        self.llama_cli = llama_cli
        self.threads = threads
        self.model = self.gguf.name

    def ask(self, prompt, max_tokens, temperature, timeout):
        # Persistent llama-server first (model already loaded; avoids
        # ~108s reload per question). CLI fallback if server is down.
        try:
            body = json.dumps({"prompt": prompt, "n_predict": max_tokens,
                "temperature": temperature, "cache_prompt": True}).encode()
            req = urllib.request.Request("http://127.0.0.1:8091/completion",
                body, {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                out = json.loads(resp.read())["content"].strip()
            if out:
                return out
        except Exception:
            pass
        r = subprocess.run(
            [self.llama_cli, "-m", str(self.gguf), "-p", prompt,
             "-n", str(max_tokens), "-c", "1024", "-t", str(self.threads),
             "--single-turn", "--no-display-prompt",
             "--temp", str(temperature)],
            capture_output=True, text=True, timeout=timeout)
        out = r.stdout
        # Strip llama-cli banner + echoed prompt, as spark.py does.
        if "\n> " in out:
            out = out.rsplit("\n> ", 1)[1].split("\n", 1)[-1]
        out = out.split("[ Prompt:")[0].strip()
        if not out:
            raise RuntimeError(
                f"llama-cli produced no answer (exit {r.returncode}): "
                f"{(r.stderr or '')[-300:]}")
        return out


# ------------------------------------------------------------------ runner
def load_questions(path, only=None, limit=None):
    data = json.loads(Path(path).read_text())
    questions = data["questions"]
    if only:
        wanted = [s.strip() for s in only.split(",") if s.strip()]
        by_id = {q["id"]: q for q in questions}
        missing = [w for w in wanted if w not in by_id]
        if missing:
            raise SystemExit(f"unknown question id(s): {', '.join(missing)}")
        questions = [by_id[w] for w in wanted]
    if limit:
        questions = questions[:limit]
    return questions


def run_brain(brain, questions, args, run_id, out_fh):
    passed = failed = skipped = 0
    category_totals = {}
    pace = brain.pace if args.pace is None else args.pace
    print(f"\n== {brain.label} ({brain.model}) ==")
    for i, q in enumerate(questions):
        if i and pace:
            time.sleep(pace)
        max_tokens = args.max_tokens or q.get("max_tokens", 128)
        started = time.monotonic()
        raw, error = "", None
        try:
            raw = brain.ask(q["prompt"], max_tokens, args.temp, args.timeout)
        except Exception as e:  # recorded as a fail, battery continues
            error = f"{type(e).__name__}: {e}"[:300]
        latency = time.monotonic() - started
        answer = clean_answer(raw)
        if error:
            ok, detail = False, error
        else:
            ok, detail = score(
                answer, q["check"],
                allow_code_execution=getattr(args, "allow_code_execution", False),
            )
        if ok is None:
            status = "SKIP"
            skipped += 1
        elif ok:
            status = "PASS"
            passed += 1
        else:
            status = "FAIL"
            failed += 1
        counts = category_totals.setdefault(q["category"], {"passed": 0, "failed": 0, "skipped": 0})
        counts[{"PASS": "passed", "FAIL": "failed", "SKIP": "skipped"}[status]] += 1
        print(f"{status}  {q['id']:<26} {latency:6.1f}s  {detail}")
        if not ok and answer:
            print(f"      answer: {answer[:200]!r}")
        out_fh.write(json.dumps({
            "run_id": run_id,
            "ts": datetime.now(timezone.utc).isoformat(),
            "brain": brain.label, "model": brain.model,
            "id": q["id"], "category": q["category"],
            "prompt": q["prompt"], "expected": q["expected"],
            "answer": answer[:2000], "pass": ok, "status": status, "detail": detail,
            "latency_s": round(latency, 3), "error": error,
        }) + "\n")
        out_fh.flush()
    attempted = passed + failed
    accuracy = (100.0 * passed / attempted) if attempted else 0.0
    print(f"score {brain.label}: {passed}/{attempted} "
          f"({accuracy:.1f}%), skipped={skipped}")
    for category, counts in sorted(category_totals.items()):
        attempted_category = counts["passed"] + counts["failed"]
        ratio = (100.0 * counts["passed"] / attempted_category
                 if attempted_category else 0.0)
        print(f"  {category:<14} {counts['passed']}/{attempted_category} "
              f"({ratio:.1f}%), skipped={counts['skipped']}")
    return {"passed": passed, "failed": failed, "skipped": skipped,
            "categories": category_totals}


def dry_run(questions):
    """Scorer unit check: each canned correct answer must pass and a
    nonsense answer must fail. No brain is called."""
    failures = 0
    for q in questions:
        # The fixed in-repository scorer fixture is trusted test code; it is
        # the only path that automatically executes the code question examples.
        ok, detail = score(clean_answer(q["dry_run_answer"]), q["check"],
                           allow_code_execution=True)
        bad_ok, _ = score("zzz", q["check"], allow_code_execution=True)
        status = "OK  " if ok and not bad_ok else "BAD "
        failures += not (ok and not bad_ok)
        print(f"{status} {q['id']:<26} correct->{ok} nonsense->{bad_ok}  {detail}")
    print(f"dry-run: {len(questions) - failures}/{len(questions)} scorer checks OK")
    return 1 if failures else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--brain", choices=["gguf", "groq", "vision", "all"],
                    help="which brain to evaluate (required unless --dry-run)")
    ap.add_argument("--dry-run", action="store_true",
                    help="scorer unit check only; calls no brain")
    ap.add_argument("--allow-code-execution", action="store_true",
                    help="execute model-generated code checks; use only inside a disposable low-privilege VM/container")
    ap.add_argument("--questions", default=str(QUESTIONS_PATH))
    ap.add_argument("--out", default=str(RESULTS_PATH),
                    help="results JSONL (appended to; see --overwrite)")
    ap.add_argument("--overwrite", action="store_true",
                    help="replace the results file instead of appending")
    ap.add_argument("--only", help="comma-separated question ids")
    ap.add_argument("--limit", type=int, help="only the first N questions")
    ap.add_argument("--max-tokens", type=int,
                    help="override per-question max_tokens for every item")
    ap.add_argument("--temp", type=float, default=0.0)
    ap.add_argument("--timeout", type=int, default=900,
                    help="per-question timeout seconds (gguf is slow; "
                         "APIs answer in seconds)")
    ap.add_argument("--gguf", default=str(GGUF_PATH))
    ap.add_argument("--llama-cli", default=LLAMA_CLI)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--groq-model", help="override the config's Groq model")
    ap.add_argument("--pace", type=float, default=None,
                    help="seconds between questions (default: 6.5 for groq "
                         "to stay under its 10 RPM cap, 0 otherwise)")
    args = ap.parse_args()

    questions = load_questions(args.questions, args.only, args.limit)
    if args.dry_run:
        return dry_run(questions)
    if not args.brain:
        ap.error("--brain is required unless --dry-run")

    names = ["gguf", "groq", "vision"] if args.brain == "all" else [args.brain]
    brains = []
    for name in names:
        if name == "gguf":
            if not Path(args.gguf).exists():
                raise SystemExit(f"GGUF not found: {args.gguf}")
            brains.append(GgufBrain(args.gguf, args.llama_cli, args.threads))
        elif name == "groq":
            brains.append(GroqBrain(args.groq_model))
        else:
            brains.append(VisionBrain())

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    mode = "w" if args.overwrite else "a"
    scores = {}
    with open(args.out, mode) as out_fh:
        for brain in brains:
            scores[brain.label] = run_brain(brain, questions, args, run_id, out_fh)
    print("\nsummary: " + ", ".join(
        f"{label} {stats['passed']}/{stats['passed'] + stats['failed']} "
        f"passed, {stats['skipped']} skipped"
        for label, stats in scores.items()))
    print(f"results appended to {args.out} (run_id {run_id})"
          if mode == "a" else f"results written to {args.out} (run_id {run_id})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
