#!/usr/bin/env python3
"""Mastery program beyond the 381 graduation.

Owner: "I want it to master everything" (2026-12-17), Luna teaches.
100 law, same as school: a track is mastered only at 100 on every
check; anything less = remediation (Luna lesson + re-teach) and
retake. No exceptions, no faked mastery.

Tracks (all subjects + careers + code):
- Every college subject (34) and career family from school.py:
  mastery check = recall EVERY fact from every unit in that
  subject across Associate->PhD / Careers I-III, answered from
  lifetime memory, whole-token keyword check (same as school).
- Code mastery: executable tasks with real tests. A task counts
  only when candidate code (his self/ creations or a solution file
  passed in) runs and passes. `mastery.py code` lists tasks;
  `mastery.py code <task> <file.py>` judges a solution for real.
- Reasoning/math: computed checks with known answers, answered
  from memory/teach-back keywords.

Honest bound (same as report card): literal everything humans
know has no finish line. Mastery here = 100 on every check in
these tracks, tracked forever, never claimed beyond the checks.
Luna is the teacher for remediation (luna_teacher.py); his own
GGUF remains his only engine.
"""
import json, os, subprocess, sys, time
from pathlib import Path
import ii_storage

ROOT = Path(__file__).resolve().parent
STATE = ii_storage.private_file("mastery_state.json", area="state", legacy=ROOT / "mastery_state.json")
LOG = ii_storage.private_file("mastery_log.jsonl", area="state", legacy=ROOT / "mastery_log.jsonl")
sys.path.insert(0, str(ROOT))

CODE_TASKS = {
 "sort": ("Write solve(xs) returning xs sorted ascending, no sorted().",
          "assert solve([3,1,2])==[1,2,3] and solve([])==[]"),
 "fib": ("Write solve(n) returning the nth Fibonacci number (fib(0)=0).",
         "assert solve(0)==0 and solve(1)==1 and solve(10)==55"),
 "palindrome": ("Write solve(s) returning True iff s is a palindrome "
                "ignoring case and non-alphanumerics.",
                "assert solve('Racecar') and not solve('hello')"),
 "gcd": ("Write solve(a,b) returning greatest common divisor.",
         "assert solve(12,18)==6 and solve(7,5)==1"),
 "wordcount": ("Write solve(s) returning dict of lowercase word counts.",
               "assert solve('a b a')=={'a':2,'b':1}"),
 "primes": ("Write solve(n) returning list of primes <= n.",
            "assert solve(10)==[2,3,5,7]"),
 "binary_search": ("Write solve(xs,x) returning index of x in sorted xs or -1.",
                   "assert solve([1,3,5],3)==1 and solve([1,3,5],4)==-1"),
 "roman": ("Write solve(n) returning Roman numeral for 1..3999.",
           "assert solve(4)=='IV' and solve(2026)=='MMXXVI'"),
}

def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"tracks": {}, "checks_taken": 0, "retakes": 0,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S")}

def save_state(s):
    ii_storage.atomic_write_text(STATE, json.dumps(s, indent=1))

def log(entry):
    entry["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    ii_storage.append_jsonl(LOG, entry)
    return entry

def subject_facts():
    """subject -> [(unit, fact, keyword)] across college+careers."""
    import school
    out = {}
    for grade, subjects in school.CURRICULUM.items():
        if grade in school.K12_GRADES:
            continue
        for subject, units in subjects.items():
            for u in units:
                for fact, kw in u["facts"]:
                    out.setdefault(subject, []).append((u["unit"], fact, kw))
    return out

def check_subject(subject, state):
    import school
    facts = subject_facts()[subject]
    questions = school.quiz_for([(f, kw) for _, f, kw in facts])
    score, results = school.take_quiz(questions)
    state["checks_taken"] += 1
    track = state["tracks"].setdefault(subject, {"attempts": 0})
    track["attempts"] += 1
    track["last_score"] = score
    track["questions"] = len(questions)
    track["mastered"] = (score == 100)
    if score < 100:
        state["retakes"] += 1
        # Remediation: Luna-labeled re-teach of missed facts.
        missed_facts = [r["fact"] for r in results if not r["correct"]]
        school.remember(
            [f"Luna teacher remediation ({subject}): {f}"
             for f in missed_facts[:20]],
            f"Luna teacher remediation for {subject} mastery "
            f"(scored {score}, 100 required)")
    log({"event": "mastery_check", "track": subject, "score": score,
         "questions": len(questions), "mastered": score == 100})
    return score, len(questions)

def judge_code(task, path, allow_execution=None):
    """Judge code only after explicit opt-in; disabled checks never grant mastery."""
    desc, test = CODE_TASKS[task]
    code = Path(path).read_text()
    enabled = (bool(allow_execution) if allow_execution is not None else
               os.environ.get("II_ALLOW_CODE_EXPERT_EXECUTION", "").strip() == "1")
    if not enabled:
        return log({
            "event": "code_mastery", "task": task, "passed": None,
            "status": "execution_disabled", "file": str(path),
            "detail": "Set II_ALLOW_CODE_EXPERT_EXECUTION=1 only in a disposable low-privilege VM/container.",
        })
    runner = code + "\n" + test + "\nprint('PASS')\n"
    try:
        r = subprocess.run([sys.executable, "-I", "-c", runner],
                           capture_output=True, text=True, timeout=30)
        ok = r.returncode == 0 and "PASS" in r.stdout
        detail = (r.stdout + r.stderr).strip()[-300:]
    except Exception as e:
        ok, detail = False, type(e).__name__
    state = load_state()
    state["checks_taken"] += 1
    track = state["tracks"].setdefault(f"Code · {task}", {"attempts": 0})
    track["attempts"] += 1
    track["last_score"] = 100 if ok else 0
    track["mastered"] = ok
    if not ok:
        state["retakes"] += 1
    save_state(state)
    return log({"event": "code_mastery", "task": task, "passed": ok,
                "file": str(path), "detail": detail})

def status(state=None):
    state = state or load_state()
    subjects = subject_facts()
    tracks = state["tracks"]
    mastered = [t for t, v in tracks.items() if v.get("mastered")]
    return {"subject_tracks": len(subjects),
            "code_tasks": len(CODE_TASKS),
            "total_tracks": len(subjects) + len(CODE_TASKS),
            "mastered": len(mastered),
            "mastered_tracks": sorted(mastered),
            "checks_taken": state["checks_taken"],
            "retakes": state["retakes"],
            "rule": "100 on every check or remediation + retake",
            "teacher": "Luna (labeled teacher, never engine)"}

def day(n=6):
    state = load_state()
    subjects = sorted(subject_facts())
    todo = [s for s in subjects
            if not state["tracks"].get(s, {}).get("mastered")][:n]
    results = []
    for s in todo:
        score, q = check_subject(s, state)
        results.append({"track": s, "score": score, "questions": q})
        save_state(state)
    return {"ran": results, "status": status(state)}

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        print(json.dumps(status(), indent=1))
    elif cmd == "day":
        print(json.dumps(day(int(sys.argv[2]) if len(sys.argv) > 2 else 6),
                         indent=1))
    elif cmd == "code" and len(sys.argv) == 2:
        print(json.dumps({k: v[0] for k, v in CODE_TASKS.items()},
                         indent=1))
    elif cmd == "code" and len(sys.argv) == 4:
        print(json.dumps(judge_code(sys.argv[2], sys.argv[3]), indent=1))
    else:
        print("usage: mastery.py status|day [n]|code [task file.py]")
        sys.exit(2)
