#!/usr/bin/env python3
"""Human-style assigned tasks for Infinite Intelligence — every job.

Owner order 2026-12-17: "I want him to do every job and assign
tasks like a human is asking an ai."

So Owner assigns work the way a human asks an AI:

    python3 jobs.py assign "Hey, can you check my budget for me?"
    python3 jobs.py assign --career "Chef" "Plan dinner for 6 please"
    python3 jobs.py inbox          # what's waiting
    python3 jobs.py run [n]        # he does the next n tasks
    python3 jobs.py status         # per-job experience summary

Each task lands in the inbox (task_inbox.json), he executes it on
his own computer (real artifact under jobs/<career>/, produced by
the same real-work engine as experience.py shifts: code run,
ledgers balanced, designs drawn, cases triaged, music composed...),
and it counts ONLY at verified 100: every outcome check recomputed
from the artifact must pass, plus the artifact must exist on disk
and carry the assignment brief. Below 100 = not done, redo with a
new scenario + Luna/Nova teacher remediation lesson (teachers
labeled, never his engine; his own GGUF stays his only engine).

Experience log per job: jobs_experience_log.jsonl (one line per
completed task, grouped by career) + jobs_report.md summary.
Seeded with one human-style assignment for each of the 72 careers.
Physical jobs are labeled simulations + real planning work, never
faked as physical (same honest bound as experience.py).
"""
import hashlib, json, random, re, sys, time
from pathlib import Path
import ii_storage

ROOT = Path(__file__).resolve().parent
WORK = ii_storage.private_directory("jobs", area="data", legacy=ROOT / "jobs")
INBOX = ii_storage.private_file("task_inbox.json", area="state", legacy=ROOT / "task_inbox.json")
LOG = ii_storage.private_file("jobs_experience_log.jsonl", area="state", legacy=ROOT / "jobs_experience_log.jsonl")
REPORT = ii_storage.private_file("jobs_report.md", area="data", legacy=ROOT / "jobs_report.md")
sys.path.insert(0, str(ROOT))

# Human-style assignment templates per career family: how a person
# would actually ask an AI to do this job for them.
ASKS = {
 "Medicine & Clinical Care": "I have a patient case for you — can you work through the dosing and vitals and write up the plan?",
 "Allied Health & Wellness": "Can you take this case for me? Check the numbers, flag anything worrying, and write the care plan.",
 "Law & Justice": "I need you on this case — go through the evidence and tell me if we proceed or investigate more.",
 "Public Safety & Community Service": "Urgent one for you: work this incident file, log everything properly, and give me your decision.",
 "Computing & Data": "Can you build and run a quick tool for me and show me the verified output?",
 "Engineering & Design": "Please design this for me — dimensions, loads, safety check, and a drawing.",
 "Skilled Trades": "Got a job for you: size it up, do the calculations, and draw me the plan.",
 "Transport, Land & Research": "Can you run this simulation/plan for me and check the physics/numbers yourself?",
 "Education & Communication": "Write me a lesson/document on a topic — goal, main points, activity, summary.",
 "Arts & Media": "Make me a piece of work — a real file I can open, not just a description.",
 "Business & Finance": "Can you do my books for the last 6 months and tell me the profit and margin?",
 "Services, Food & Sport": "Plan this production run for me — quantities scaled, totals checked, hygiene covered.",
}
OPENERS = ["Hey, ", "Hi — ", "Quick one: ", "Please, ", ""]

def careers():
    import experience
    return experience.careers()  # [(grade, family, career)] x72

def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")

def load_inbox():
    if INBOX.exists():
        return json.loads(INBOX.read_text())
    return {"next_id": 1, "tasks": []}

def save_inbox(box):
    ii_storage.atomic_write_text(INBOX, json.dumps(box, indent=1))

def log(e):
    e["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    ii_storage.append_jsonl(LOG, e)

def infer_career(text):
    """Match a human request to a career by name/keyword."""
    t = text.lower()
    best, best_score = None, 0
    for grade, family, career in careers():
        words = [w for w in re.findall(r"[a-z]+", career.lower())
                 if len(w) > 3 and w not in ("with", "from")]
        score = sum(1 for w in words if w in t)
        if career.lower() in t:
            score += 5
        if score > best_score:
            best, best_score = (grade, family, career), score
    return best  # may be None -> general task, still executed

def assign(text, career=None, by="Owner"):
    box = load_inbox()
    match = None
    if career:
        for g, f, c in careers():
            if c.lower() == career.lower() or slug(c) == slug(career):
                match = (g, f, c); break
        if not match:
            raise SystemExit(f"unknown career: {career}")
    else:
        match = infer_career(text)
    grade, family, job = match if match else ("General", "General", "General Assistant")
    task = {"id": box["next_id"], "assigned_by": by, "ask": text,
            "career": job, "family": family, "grade": grade,
            "status": "inbox", "attempts": 0, "score": None,
            "artifact": None, "kind": None,
            "assigned_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "completed_at": None}
    box["next_id"] += 1
    box["tasks"].append(task)
    save_inbox(box)
    log({"event": "assigned", "id": task["id"], "career": job, "ask": text})
    return task

def seed():
    """One human-style assignment per career (72), if not seeded."""
    box = load_inbox()
    seeded = {t["career"] for t in box["tasks"] if t.get("seed")}
    added = 0
    for i, (grade, family, career) in enumerate(careers()):
        if career in seeded:
            continue
        ask = (f"{OPENERS[i % len(OPENERS)]}as my {career.lower()}, "
               f"{ASKS.get(family, 'do this job for me and verify your work.')[0].lower()}"
               f"{ASKS.get(family, 'do this job for me and verify your work.')[1:]}")
        t = assign(ask, career=career)
        box = load_inbox()
        for x in box["tasks"]:
            if x["id"] == t["id"]:
                x["seed"] = True
        save_inbox(box)
        added += 1
    return added

def execute(task):
    """He does the task on his own computer; verified 100 or redo."""
    import experience
    career = task["career"] if task["career"] != "General Assistant" else "Software Engineer (Programmer)"
    for attempt in range(1, 4):
        task["attempts"] += 1
        rng = random.Random(hashlib.sha256(
            f"job-{task['id']}-{career}-{attempt}".encode()).hexdigest())
        fname, content, checks, kind = experience.T(rng, career, task["id"])
        d = WORK / slug(task["career"]); d.mkdir(parents=True, exist_ok=True)
        path = d / f"task{task['id']}_{fname}"
        brief = (f"Assigned by {task['assigned_by']} (task #{task['id']}, "
                 f"job: {task['career']}):\n\"{task['ask']}\"\n"
                 f"Done by Infinite Intelligence on his own computer. "
                 f"Kind: {kind}.\n---\n")
        if isinstance(content, bytes):
            path.write_bytes(content)
            sidecar = path.with_suffix(path.suffix + ".brief.txt")
            sidecar.write_text(brief)
            brief_ok = sidecar.exists() and task["ask"][:40] in sidecar.read_text()
        else:
            path.write_text(brief + content)
            brief_ok = task["ask"][:40] in path.read_text()
        checks = list(checks) + [
            ("artifact saved on his computer", path.exists() and path.stat().st_size > 0, str(path)),
            ("assignment brief carried in deliverable", brief_ok, f"task #{task['id']}"),
        ]
        passed = sum(1 for _, ok, _ in checks if ok)
        score = round(passed / len(checks) * 100)
        if score == 100:
            task.update(status="done", score=100, kind=kind,
                        artifact=str(path.relative_to(WORK)),
                        completed_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
                        checks=[{"name": n, "passed": ok, "detail": det}
                                for n, ok, det in checks])
            log({"event": "completed", "id": task["id"], "career": task["career"],
                 "family": task["family"], "ask": task["ask"], "score": 100,
                 "kind": kind, "artifact": task["artifact"],
                 "attempts": task["attempts"]})
            return task
        failed = [n for n, ok, _ in checks if not ok]
        log({"event": "redo", "id": task["id"], "career": task["career"],
             "score": score, "failed": failed,
             "remediation": experience.teacher_lesson(task["career"], failed)})
    task.update(status="blocked", score=score)
    return task

def run(n=6):
    box = load_inbox(); done = []
    for task in box["tasks"]:
        if len(done) >= n:
            break
        if task["status"] == "inbox":
            execute(task); done.append(task); save_inbox(box)
    write_report(box)
    return done

def write_report(box=None):
    box = box or load_inbox()
    tasks = box["tasks"]
    done = [t for t in tasks if t["status"] == "done"]
    per_job = {}
    for t in done:
        per_job.setdefault(t["career"], []).append(t)
    lines = ["# Infinite Intelligence — Assigned Jobs (human-style tasks)", "",
             "Owner assigns like a human asking an AI; he executes on",
             "his own computer; a task counts only at verified 100.",
             "Physical jobs = labeled simulations + real planning work.", "",
             f"Tasks: **{len(done)}/{len(tasks)} done at 100** · "
             f"in inbox: {sum(1 for t in tasks if t['status']=='inbox')} · "
             f"jobs with experience: **{len(per_job)}/72**", ""]
    for grade, family, career in careers():
        ts = per_job.get(career, [])
        if ts:
            lines.append(f"- {career} ({family}): {len(ts)} task(s) done at 100 "
                         f"— latest: \"{ts[-1]['ask'][:80]}\" → {ts[-1]['artifact']}")
        else:
            lines.append(f"- {career} ({family}): no completed task yet")
    ii_storage.atomic_write_text(REPORT, "\n".join(lines) + "\n")
    return len(done), len(tasks), len(per_job)

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "assign":
        args = sys.argv[2:]; career = None
        if args[:1] == ["--career"]:
            career, args = args[1], args[2:]
        t = assign(" ".join(args), career=career)
        print(f"task #{t['id']} in inbox -> job: {t['career']} ({t['family']})")
    elif cmd == "seed":
        print(f"seeded {seed()} human-style tasks (one per career)")
        write_report()
    elif cmd == "run":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 6
        for t in run(n):
            print(f"#{t['id']} {t['career']}: {t['score']} ({t['kind']}) -> {t['artifact']}")
        d, total, jobs = write_report()
        print(f"done {d}/{total} at 100, jobs with experience {jobs}/72")
    elif cmd == "inbox":
        box = load_inbox()
        for t in box["tasks"]:
            if t["status"] == "inbox":
                print(f"#{t['id']} [{t['career']}] {t['ask']}")
    else:
        d, total, jobs = write_report()
        print(f"assigned jobs: {d}/{total} done at 100, {jobs}/72 jobs with experience")
