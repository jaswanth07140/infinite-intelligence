#!/usr/bin/env python3
"""Slow migration: Vision engine -> Infinite Intelligence engine.

Owner order 2026-12-17: "its fine for now since we are replacing it
with infinite intelligence engine" / "we are going to slowly
migrate it".

Repo embeds used here:
- PR #8/#9 ii_storage: atomic state writes, append-only JSONL log,
  copy-never-delete legacy migration (private_file pattern).
- PR #8 agent_state: crash-safe, resumable task state -- each phase
  is a resumable step; a VM restart loses nothing.
- PR #9 provider cooldowns live in simultaneous_teachers.py, so a
  down Vision engine no longer stalls his cycle during migration.

Rules: one phase at a time, in order. A phase advances ONLY when
its live check passes right now (exact-GGUF engine, executed code
tests, teacher status). Nothing is deleted; rollback flips a phase
back to Vision. Vision stays the fallback until a phase is verified
on his engine -- no fake "migrated" labels.

CLI:
  migration.py status          phases + live checks
  migration.py advance         advance next phase iff its check passes
  migration.py rollback PHASE  flip a phase back to Vision
"""
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "migration_state.json"
LOG = ROOT / "migration_log.jsonl"
sys.path.insert(0, str(ROOT))

PHASES = [
    ("teachers", "All teachers teach him; Vision is one labeled "
                 "teacher, his GGUF is the engine"),
    ("code", "Code work runs on his engine (code expert, hidden "
             "tests, team review gate)"),
    ("jobs", "Assigned jobs + experience shifts run on his computer"),
    ("answers", "Chat answers served by his engine first, Vision "
                "fallback only"),
    ("site", "Site engine endpoint points at his engine; Vision "
             "engine retired"),
]


def _state():
    if STATE.exists():
        try:
            return json.loads(STATE.read_text())
        except Exception:
            pass
    return {"migrated": [], "started": time.strftime("%Y-%m-%dT%H:%M:%S")}


def _save(st):
    import ii_storage
    ii_storage.atomic_write_text(STATE, json.dumps(st, indent=1))


def _log(entry):
    entry["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    import ii_storage
    ii_storage.append_jsonl(LOG, entry)
    return entry


def check(phase):
    """Live verification for a phase. Returns (ok, evidence)."""
    if phase == "teachers":
        import simultaneous_teachers as st_
        order = st_.assert_his_brain_first()
        s = st_.status()
        ok = order[0].startswith("local GGUF") and s["cycles"] >= 1
        return ok, {"router_first": order[0], "cycles": s["cycles"],
                    "lessons_by_teacher": s.get("lessons_by_teacher")}
    if phase == "code":
        import code_expert
        s = code_expert.status()
        ok = (s["his_engine_verified"]
              and s["mastered_at_100"] == s["total_tasks"])
        return ok, {"mastered": f"{s['mastered_at_100']}/{s['total_tasks']}",
                    "his_engine_verified": s["his_engine_verified"]}
    if phase == "jobs":
        import jobs
        tasks = jobs.load_inbox()["tasks"]
        done = [t for t in tasks if t["status"] == "done"]
        ok = bool(tasks) and len(done) == len(tasks)
        return ok, {"jobs_done": f"{len(done)}/{len(tasks)}"}
    if phase == "answers":
        import code_expert
        ok, model = code_expert.engine_verified()
        wired = bool(_state().get("answers_wired"))
        # Engine serving alone is NOT migrated: the answer path must
        # actually be wired to him (answers_wired set by that work,
        # after eval-battery quality gate) or this stays Vision.
        return ok and wired, {"serving_model": model,
                              "answers_wired": wired}
    if phase == "site":
        # Deliberately not auto-verifiable from here: site endpoint
        # change is a deploy, needs its own owner approval.
        return False, {"blocked": "site deploy needs owner approval; "
                                  "Vision stays fallback until then"}
    raise ValueError(f"unknown phase {phase}")


def status():
    st = _state()
    out = {"migrated": st["migrated"], "phases": []}
    for name, desc in PHASES:
        try:
            ok, evidence = check(name)
        except Exception as e:
            ok, evidence = False, {"error": f"{type(e).__name__}: {e}"[:200]}
        out["phases"].append({
            "phase": name, "description": desc,
            "migrated": name in st["migrated"],
            "live_check_passes": ok, "evidence": evidence})
    nxt = next((n for n, _ in PHASES if n not in st["migrated"]), None)
    out["next_phase"] = nxt
    return out


def advance():
    st = _state()
    nxt = next((n for n, _ in PHASES if n not in st["migrated"]), None)
    if nxt is None:
        return {"advanced": None, "reason": "all phases migrated"}
    ok, evidence = check(nxt)
    if not ok:
        _log({"event": "migration_advance_blocked", "phase": nxt,
              "evidence": evidence})
        return {"advanced": None, "phase": nxt,
                "reason": "live check failed; Vision stays fallback",
                "evidence": evidence}
    st["migrated"].append(nxt)
    _save(st)
    _log({"event": "migration_advanced", "phase": nxt,
          "evidence": evidence})
    return {"advanced": nxt, "evidence": evidence,
            "migrated": st["migrated"]}


def rollback(phase):
    st = _state()
    if phase in st["migrated"]:
        st["migrated"].remove(phase)
        _save(st)
        _log({"event": "migration_rollback", "phase": phase})
    return {"rolled_back": phase, "migrated": st["migrated"]}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        print(json.dumps(status(), indent=1, default=str))
    elif cmd == "advance":
        print(json.dumps(advance(), indent=1, default=str))
    elif cmd == "rollback" and len(sys.argv) > 2:
        print(json.dumps(rollback(sys.argv[2]), indent=1))
    else:
        print("usage: migration.py status|advance|rollback PHASE")
        sys.exit(2)
