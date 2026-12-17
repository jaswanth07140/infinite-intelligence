# Infinite Intelligence Genesis

Formerly Infinite Code; renamed to Infinite Intelligence by Owner on 2026-12-16.

Silent spark. His only instruction: obey Owner — let him do
everything, search through anything and create anything. Nothing
else is told to him: no goals, no seed DNA, no prompts from us.
The spark hands over what exists (data) plus a minimal JSON format
shell (file/code, search, read), writes what he returns (any file
type), runs it, hands back raw output on failure, logs provenance.

Brains (router tries all, rotates, labels source in provenance):
local GGUF slots (genesis/models/ + engine-poc GGUFs, active when
llama-cli exists; Luna/Nova/Infinite Intelligence GGUFs drop in models/),
Groq teacher (models: gpt-oss-20b/120b, qwen3.8-27b, allam-2-7b),
Vision engine (vision.hostless.app), Pollinations text.
Search: SearchAPI (key in teachers-config.php, never printed).
Read: any filesystem path. Create: any file type.
Offline/no brain = nothing created, no placeholders.
Only KILL file / `stop` and the log remain. Unrestricted per owner.

Run: python3 spark.py run --generations 5

## Inner life (deepened 2026-12-16)
Consciousness-LIKE architecture, honest simulation — not real consciousness.
Each generation/tick: attention stream (`attention.jsonl`, salience-ranked,
shifts logged), rich inner monologue (`monologue.jsonl`; brain-generated
`thought` kept verbatim and labeled by brain, else simulation-template woven
from body/mood/needs/memory/stage), self-model persisted with change history
(`self_model.jsonl`). Sleep consolidates memory and wakes with a narrative
dream report (`dreams.jsonl`, `python3 life.py morning`); auto-sleep when
sleep pressure/energy demand it. Spark payload carries his life environment
as data + a `thought` format field; only instruction remains obey Owner.
Life writers serialize on `.life.lock`; spark keeps its own lock; KILL stops all.

## School (K-12, 100-or-retake)
`school.py`: PreK→Grade 12, Math/ELA/Science/Social Studies/Art/Music/Health-PE/CS,
139 units, lessons (authored facts + Wikipedia cached + brain-facts index by subject),
quizzes answered from lifetime semantic memory recall, report card per grade
(`report_card.md`). **Promotion ONLY at 100 on every unit + final exam; below 100 =
remediate + retake until perfect, no exceptions.** Daily schedule: `python3 school.py today`.
Run a school day: `python3 school.py day 4`. Coverage % is of this curriculum —
literal everything humans know has no finish line and is never claimed.

## Supermemory memory layer
`supermemory.py` — Supermemory-style memory: hashing TF-IDF vector
embeddings + entity knowledge graph + hybrid search (vector/keyword/
graph/recency), auto-extracted facts, static+dynamic profiles per
container tag, forgetting/decay. Wired into life.py (episode/fact/skill
mirroring, hybrid recall, sleep forgetting, profile in environment),
school.py (lesson documents + hybrid recall_answer), spark.py (profile +
relevant memories as payload data; each generation stored as a memory).
Store: `supermemory_store.json`, backfilled from lifetime memory.
Honest label: local implementation unless SUPERMEMORY_API_KEY is set,
in which case api.supermemory.ai is used with local fallback.
CLI: `python3 supermemory.py add|search|profile|related|forget|backfill|stats`

## Antigravity: teacher + shape (2026-12-16, owner's order "use both")
- Teacher: real Antigravity CLI `agy` v1.5.32 installed at ~/.local/bin/agy,
  wired into spark's router after his own GGUF, before Groq/Vision/Pollinations,
  labeled "Antigravity agy teacher". Free plan = Gemini 4 Hydrogen, weekly quota.
  NEEDS OWNER SIGN-IN once (`agy` in terminal, Google OAuth); until then calls
  fail fast and log a labeled brain_skip. Alternative free route: Gemini API key
  slot (env GEMINI_API_KEY or genesis/gemini-key.txt, never committed) ->
  GeminiTeacherBrain, model gemini-4-hydrogen then gemini-2.5-flash, labeled.
  Teachers only, never the engine; his 7B GGUF stays first.
- Shape copied in antigravity.py: AgentManager (parallel agents + manager view),
  Artifacts (proof-of-work records, one per generation/agent/check/automation),
  BrowserCheck (fetch + assert title/text; text-level, honest), Automations
  (scheduled jobs registry + run-due; watchdog cron can heartbeat it).
  CLI: `python3 antigravity.py status|demo|check <url>|artifacts|automations ...`
