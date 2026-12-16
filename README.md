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
Read: ordinary project files only; hidden files and known memory/state/credential files are blocked. Create: allowlisted reviewable file types.
Offline/no brain = nothing created, no placeholders.
Only KILL file / `stop` and the log remain. See the security defaults below.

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
\n\n## Security defaults\nGenerated code execution is disabled by default. Keep `II_ALLOW_GENERATED_EXECUTION` unset during normal use. If execution is deliberately enabled, use a disposable, isolated sandbox without credentials or personal files. See [SECURITY.md](SECURITY.md). A CI workflow compiles the Python files and runs safety tests.\n

## Security defaults
Generated code execution is disabled by default. Keep `II_ALLOW_GENERATED_EXECUTION` unset during normal use. If execution is deliberately enabled, use a disposable, isolated sandbox without credentials or personal files. Model context excludes known memory/state and credential-like files. See [SECURITY.md](SECURITY.md). CI compiles the primary Python modules and runs safety tests.
