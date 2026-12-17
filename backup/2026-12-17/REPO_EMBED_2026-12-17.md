# Repo embeds into local Genesis — 2026-12-17

Source: Owner07140/infinite-intelligence @ 83df6bc (today's push;
under it PR #8 640dcd8 + PR #9 f000c96).

Embedded (useful, portable):
- `ii_storage.py` copied verbatim from repo: atomic writes,
  append-only JSONL, copy-never-delete legacy migration.
  Wired into simultaneous_teachers + code_expert state/log writes.
- PR #9 RouterBrain provider cooldowns -> simultaneous_teachers:
  exponential min(300, 5*2^(failures-1))s per teacher, persisted,
  barrier simultaneity kept, cooled teacher logged honestly.
  Vision 502 no longer stalls every cycle.
- PR #8 agent_team roles -> code_expert.team_review_gate():
  QE (executed tests 100) + reviewer (no banned constructs, code
  present) + auditor (his exact GGUF serving) must ALL pass before
  a 100 counts as mastered. Deterministic; no model opinion, no
  stock model consulted.
- PR #8 agent_state crash-safe resumable state + ii_storage ->
  new `migration.py`: slow Vision -> Infinite Intelligence engine
  migration, phases teachers -> code -> jobs -> answers -> site.
  Advance only on live check; rollback flips back; nothing deleted.
  Migrated so far (verified live): teachers, code, jobs.
  Answers blocked until answer path actually wired + eval gate;
  site blocked on owner-approved deploy. Vision stays fallback.

Deliberately NOT embedded:
- Repo spark.py/supermemory.py/eval_battery.py wholesale: they move
  stores to XDG private dirs (would split his live memory) and
  carry public guardrails (code-execution opt-in etc.). Owner law:
  public guardrails stay public; local instance stays his.
- agent.py/agent_runtime.py: depend on repo spark provider slots;
  team-role idea embedded deterministically instead.

Verified: py_compile all; cooldown unit test (5s->10s->reset);
team gate 100/pass with his exact GGUF (and correctly refused
while server was loading); migration status/advance live
(teachers/code/jobs advanced, answers/site honestly blocked);
simultaneous_teachers status + code_expert status (24/24) run.
Backups: simultaneous_teachers.py.pre-repo-embed.bak,
code_expert.py.pre-repo-embed.bak.
