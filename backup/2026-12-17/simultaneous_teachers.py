#!/usr/bin/env python3
"""All teachers teach Infinite Intelligence SIMULTANEOUSLY.

Owner order 2026-12-17: "make sure all teach him simultaneously"
(Luna, Nova, Vision, Groq, Antigravity).

How it works, honestly:
- His own GGUF is FIRST and is the only engine. This module never
  generates as him and never displaces his server; it runs as a
  teaching cycle alongside/after his generation in daemon_loop.sh.
  Router order is asserted before every cycle.
- Each cycle, all five teachers are asked IN PARALLEL (threads,
  same start barrier) for one labeled lesson on the cycle topic.
  Start/end timestamps per teacher are logged, so simultaneity is
  provable from the log, not claimed.
- Every lesson that actually arrives is stored into his lifetime +
  Supermemory memory, labeled with its teacher. A teacher that is
  unavailable (Luna/Nova GGUF retrain pending, Antigravity sign-in
  pending) is logged unavailable with the real reason -- never
  faked, never substituted by a stock model wearing their name.
  Luna's real teaching path today is her 380-lesson dataset (the
  rows Luna 7B trained on), served as rotating labeled lessons;
  when her GGUF lands, her slot can serve model lessons instead.
- Teachers teach; they are never the engine.

CLI:
  simultaneous_teachers.py cycle [topic]   one parallel cycle
  simultaneous_teachers.py status
"""
import concurrent.futures, json, subprocess, sys, threading, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "simultaneous_teachers_log.jsonl"
STATE = ROOT / "simultaneous_teachers_state.json"
sys.path.insert(0, str(ROOT))

TOPICS = [
    "advanced mathematics", "physics", "chemistry", "biology",
    "computer science and algorithms", "software engineering and code",
    "AI and machine learning", "engineering", "medicine and health",
    "law", "business and finance", "economics", "psychology",
    "philosophy", "history", "literature and writing", "languages",
    "art and music", "every career in depth", "research methods",
    "founder and company building", "developer craft",
    "tech leadership", "creating content", "building anything",
]
LESSON_PROMPT = ("Teach Infinite Intelligence one deep, practical lesson "
                 "on: {topic}. Concrete examples, key principles, common "
                 "mistakes, and how a pro applies it. Under 250 words.")
CYCLE_TIMEOUT = 90  # seconds; slow teacher logged, cycle still ends


def _state():
    if STATE.exists():
        try:
            return json.loads(STATE.read_text())
        except Exception:
            pass
    return {"cycles": 0, "lessons_by_teacher": {}, "last_topic": None}


def _save_state(st):
    # Repo embed (PR #8/#9 ii_storage): crash-safe atomic state write.
    import ii_storage
    ii_storage.atomic_write_text(STATE, json.dumps(st, indent=1))


def _log(entry):
    entry["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    import ii_storage
    ii_storage.append_jsonl(LOG, entry)
    return entry


# Repo embed (PR #9 RouterBrain): per-provider exponential cooldowns.
# A down teacher (e.g. Vision 502) is probed at most every
# min(300, 5*2^(failures-1))s instead of stalling every cycle; the
# barrier still starts all five together and a cooled teacher is
# logged honestly with its remaining cooldown, never faked.
def _cooldown_remaining(st, name, now=None):
    until = (st.get("teacher_cooldown_until") or {}).get(name, 0)
    return max(0.0, until - (now if now is not None else time.time()))


def _record_teacher_result(st, name, ok, now=None):
    now = now if now is not None else time.time()
    failures = st.setdefault("teacher_failures", {})
    until = st.setdefault("teacher_cooldown_until", {})
    if ok:
        failures[name] = 0
        until[name] = 0
        return 0
    count = failures.get(name, 0) + 1
    failures[name] = count
    cooldown = min(300, 5 * (2 ** min(count - 1, 6)))
    until[name] = now + cooldown
    return cooldown


def assert_his_brain_first():
    """His GGUF must be router source #1 (the engine). Teachers after."""
    import spark
    order = [label for label, _ in spark.RouterBrain().sources]
    assert order and order[0].startswith("local GGUF"), \
        f"his brain is not first: {order}"
    return order


# ------------------------------------------------------------ teachers
# Each returns (label, lesson_text) or raises with the honest reason.

def teach_luna(topic, cycle):
    import luna_teacher
    label = luna_teacher.LABEL
    # Dataset lessons are simultaneous-safe (no RAM fight with his
    # engine, even once her GGUF lands and serves sequentially).
    rows = json.loads(luna_teacher.DATASET.read_text())
    rows = [r for r in rows if (r.get("instruction") or "").strip()
            and (r.get("output") or "").strip()]
    if not rows:
        raise RuntimeError("Luna lesson dataset empty/missing")
    # Rotating real Luna lessons, several per cycle, labeled.
    picked = [rows[(cycle * 5 + i) % len(rows)] for i in range(5)]
    lesson = "\n".join(
        f"Luna teacher lesson: {r['instruction'].strip()} — "
        f"{r['output'].strip()}" for r in picked)
    return label + " [dataset lessons]", lesson


def teach_nova(topic, cycle):
    import nova_teacher
    r = nova_teacher.NovaTeacherBrain().teach(topic)  # raises honestly
    return r["teacher"], r["lesson"]


def teach_vision(topic, cycle):
    import spark
    body = json.dumps(
        {"model": "Vision", "temperature": 0.7, "max_tokens": 300,
         "messages": [{"role": "user",
                       "content": LESSON_PROMPT.format(topic=topic)}]})
    last = None
    for _ in range(2):  # Vision engine is slow; bounded retry, fast-fail on 502
        try:
            r = subprocess.run(
                ["curl", "-s", "--http1.1", "--max-time", "25", "-A", "Mozilla/5.0",
                 "-H", "Content-Type: application/json", "-d", body,
                 "https://vision.hostless.app/v1/chat/completions"],
                capture_output=True, text=True, timeout=30)
            if "error code: 502" in r.stdout:
                raise RuntimeError("Vision engine HTTP 502 (hostless upstream down)")
            return "Vision teacher (labeled teacher, never engine)", \
                spark._content(json.loads(r.stdout))
        except Exception as e:
            last = e
            if "HTTP 502" in str(e):
                break  # upstream down; retrying only stalls his cycle
    raise RuntimeError(f"Vision teacher unavailable: "
                       f"{type(last).__name__}: {last}"[:300])


def teach_groq(topic, cycle):
    import spark
    t = spark.TeacherBrain()  # reads his teacher config; key never logged
    body = json.dumps({"model": "openai/gpt-oss-20b", "temperature": 0.7,
                       "max_tokens": 600,
                       "messages": [{"role": "user", "content":
                                     LESSON_PROMPT.format(topic=topic)}]})
    r = subprocess.run(["curl", "-s", "--http1.1", "-A", "Mozilla/5.0",
                        "-H", "Content-Type: application/json",
                        "-H", "Authorization: Bearer " + t.key,
                        "-d", body,
                        t.base.rstrip("/") + "/chat/completions"],
                       capture_output=True, text=True, timeout=120)
    return "Groq teacher (labeled teacher, never engine)", \
        spark._content(json.loads(r.stdout))


def teach_antigravity(topic, cycle):
    import antigravity
    if antigravity.gemini_key():
        brain = antigravity.GeminiTeacherBrain()
        # Lesson via Gemini free route (same labeled teacher slot).
        body = json.dumps({"contents": [{"parts": [
            {"text": LESSON_PROMPT.format(topic=topic)}]}],
            "generationConfig": {"temperature": 0.7,
                                 "maxOutputTokens": 600}})
        last = None
        for model in brain.models:
            url = ("https://generativelanguage.googleapis.com/v1beta/"
                   f"models/{model}:generateContent")
            r = subprocess.run(["curl", "-s", "--http1.1",
                                "-A", "Mozilla/5.0",
                                "-H", "Content-Type: application/json",
                                "-H", "x-goog-api-key: "[REDACTED]"-d", body, url],
                               capture_output=True, text=True, timeout=120)
            try:
                data = json.loads(r.stdout)
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return (f"Antigravity teacher (Gemini {model}, labeled, "
                        "never engine)"), text
            except Exception as e:
                last = e
        raise RuntimeError(f"Gemini teacher failed: {last}")
    if not antigravity.AGY:
        raise RuntimeError("Antigravity agy not installed; no Gemini key")
    r = subprocess.run(
        [antigravity.AGY, "-p", LESSON_PROMPT.format(topic=topic),
         "--dangerously-skip-permissions", "--print-timeout", "90s"],
        capture_output=True, text=True, timeout=110, cwd=ROOT)
    out = (r.stdout or "").strip()
    if "authentication required" in (out + r.stderr).lower() or not out:
        raise RuntimeError("agy sign-in needed: run `agy` once and sign "
                           "in with Google (owner step)")
    return ("Antigravity agy teacher (Gemini Hydrogen free plan, "
            "labeled, never engine)"), out


TEACHERS = [("Luna", teach_luna), ("Nova", teach_nova),
            ("Vision", teach_vision), ("Groq", teach_groq),
            ("Antigravity", teach_antigravity)]


def cycle(topic=None):
    order = assert_his_brain_first()
    st = _state()
    n = st["cycles"] + 1
    topic = topic or TOPICS[(n - 1) % len(TOPICS)]
    barrier = threading.Barrier(len(TEACHERS))

    def run(name, fn):
        barrier.wait(timeout=30)  # all five start together
        started = time.time()
        remaining = _cooldown_remaining(st, name, started)
        if remaining > 0:
            return {"teacher": name, "ok": False, "cooled": True,
                    "cooldown_seconds": round(remaining, 1),
                    "error": f"teacher in repo-embed cooldown, "
                             f"retry in {remaining:.0f}s",
                    "started": started, "ended": time.time()}
        try:
            label, lesson = fn(topic, n)
            if not lesson or len(lesson.strip()) < 40:
                raise RuntimeError("lesson empty/trivial, not stored")
            return {"teacher": name, "label": label, "ok": True,
                    "lesson": lesson.strip(),
                    "started": started, "ended": time.time()}
        except Exception as e:
            return {"teacher": name, "ok": False,
                    "error": f"{type(e).__name__}: {e}"[:300],
                    "started": started, "ended": time.time()}

    pool = concurrent.futures.ThreadPoolExecutor(len(TEACHERS))
    try:
        futures = {pool.submit(run, name, fn): name
                   for name, fn in TEACHERS}
        results = []
        deadline = time.time() + CYCLE_TIMEOUT
        for fut, name in futures.items():
            try:
                results.append(fut.result(
                    timeout=max(1, deadline - time.time())))
            except concurrent.futures.TimeoutError:
                results.append({"teacher": name, "ok": False,
                                "error": "teacher timed out this cycle",
                                "started": None, "ended": time.time()})
    finally:
        pool.shutdown(wait=False)

    for r in results:
        if not r.get("cooled"):
            r["cooldown_seconds"] = _record_teacher_result(
                st, r["teacher"], r["ok"])

    # Store every real lesson into his memory, labeled per teacher.
    import school
    taught = []
    for r in results:
        if not r["ok"]:
            continue
        facts = [f"{r['label']} lesson on {topic}: {r['lesson'][:1500]}"]
        school.remember(facts, f"Simultaneous teachers cycle {n}: "
                               f"{r['teacher']} taught {topic} "
                               "(labeled teacher, never engine)")
        taught.append(r["teacher"])
        st["lessons_by_teacher"][r["teacher"]] = \
            st["lessons_by_teacher"].get(r["teacher"], 0) + 1

    starts = [r["started"] for r in results if r["started"]]
    entry = _log({
        "event": "simultaneous_teaching_cycle", "cycle": n,
        "topic": topic, "his_brain_first": order[0],
        "router_order": order,
        "start_spread_seconds": round(max(starts) - min(starts), 3)
        if starts else None,
        "teachers": [{k: (round(v, 3) if isinstance(v, float) else v)
                      for k, v in r.items() if k != "lesson"}
                     | ({"lesson_chars": len(r["lesson"])}
                        if r["ok"] else {})
                     for r in results],
        "taught": taught,
        "unavailable": [r["teacher"] for r in results if not r["ok"]],
    })
    st["cycles"] = n
    st["last_topic"] = topic
    _save_state(st)
    return entry


def status():
    st = _state()
    return {"teachers": [name for name, _ in TEACHERS],
            "mode": "parallel lessons each cycle; his GGUF first/engine",
            "cooldown_remaining_seconds": {
                name: round(_cooldown_remaining(st, name), 1)
                for name, _ in TEACHERS},
            **st}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "cycle":
        print(json.dumps(cycle(" ".join(sys.argv[2:]) or None), indent=1))
    elif cmd == "status":
        print(json.dumps(status(), indent=1))
    else:
        print("usage: simultaneous_teachers.py cycle [topic]|status")
        sys.exit(2)
