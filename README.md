# Infinite Intelligence

A modular personal AI platform built around a provider router, local model support,
research tools, persistent memory, a learning simulation, and a goal-driven agent.
The project aims to become a strong general-purpose assistant; it does not claim
to outperform Apple Intelligence, Microsoft Copilot, or Claude without independent,
repeatable evaluations that demonstrate that result.

## Quick start

Requirements: Python 3.11 or newer. The core uses the Python standard library.

```bash
python3 --version
python3 -m compileall -q *.py tests
python3 -m unittest discover -s tests -v
python3 eval_battery.py --dry-run
```

Configure AI providers using environment variables or a private configuration file
outside the repository. Never commit API keys. Provider availability, model names,
rate limits, and free-tier quotas change; run `python3 spark.py doctor` for local
configuration checks where supported. A static check does not prove live API access.

## Goal-driven agent

The agent can plan a task, research public web pages, read and write files, call
tools, checkpoint its progress, resume, and optionally use a multi-role review pass.

```bash
# Inspect the tools and default permissions
python3 agent.py --list-tools

# Run a task in the restricted workspace
python3 agent.py "Research a topic, write a report, and check it for errors" --steps 40

# Use the strategist, domain specialist, quality engineer, reviewer, and auditor passes
python3 agent.py "Inspect this project, propose improvements, and run its tests" --team --steps 40

# Check, stop, and resume a task
python3 agent.py --status
python3 agent.py --stop
python3 agent.py --resume --steps 40
```

The default `workspace` mode confines the agent's file tools to a dedicated workspace
under `~/.local/share/infinite-intelligence/workspace` (or `$XDG_DATA_HOME`).
It does not expose arbitrary shell or package installation.

`--mode trusted` exposes shell commands and package installation using the permissions
of the operating-system account running the program. This is **not a sandbox**.
The workspace setting does not confine shell commands. Use a dedicated low-privilege
account or a disposable virtual machine/container for trusted tasks.

Team mode runs strategist, specialist, and quality roles before the coordinator,
then reviews actions and audits completion. When several providers are configured,
each role starts from a different provider in the router and can fall back if it fails.
With one available provider, roles are separate reasoning passes from that same model.
Provider attribution is retained in the team findings. Reviewer and auditor results
are helpful quality checks, not hard security boundaries.

## Provider router and Genesis

`spark.py` can route requests to configured local GGUF and hosted providers. It labels
the provider that answered, applies provider cooldowns after repeated failures, and
uses structured responses for agent tool calls.

```bash
python3 spark.py doctor
python3 spark.py run --generations 5
```

The legacy Genesis loop saves generated Python and shell files without executing them
by default. To enable execution, set `II_EXECUTE_GENERATED=1`; do this only in a disposable
low-privilege environment after inspecting the code. This option does not sandbox code.

## Private state and migration

Runtime data is stored outside the source checkout:

- User data: `~/.local/share/infinite-intelligence` (or `$XDG_DATA_HOME`).
- State, checkpoints, logs, and evaluation results: `~/.local/state/infinite-intelligence`
  (or `$XDG_STATE_HOME`).

Set `II_DATA_DIR` or `II_STATE_DIR` to override the defaults. The first run copies
existing regular legacy files from the checkout into the private locations, without
deleting the originals. Files and directories receive restrictive permissions on
POSIX systems. Atomic writes reduce corruption after interrupted updates.

The ignore rules prevent many new runtime files from being added, but do not untrack
files already committed and do not erase Git history. Existing tracked personal state
must be reviewed separately before the repository is considered private or sanitized.

## Mastery, code practice, experience, and jobs

The optional mastery, code-expert, experience, and jobs workflows store their state,
logs, reports, and generated artifacts in private XDG data/state directories. Existing
checkout files are copied on first use; the original tracked copies are not deleted.

Model-written Python in the code-expert and mastery judges is skipped by default.
To run those checks, set `II_ALLOW_CODE_EXPERT_EXECUTION=1` only inside a disposable,
low-privilege VM/container. This is an execution opt-in, not a sandbox.

```bash
python3 mastery.py status
python3 code_expert.py list
python3 experience.py status
python3 jobs.py inbox
```

## Learning and memory

- `life.py`: an explicitly labeled simulation with persistent episodic, semantic, and
  procedural memory plus attention, sleep, and self-model records. It is not conscious
  or sentient.
- `school.py`: a PreK-to-Grade-12 curriculum and report-card workflow.
- `supermemory.py`: local hybrid retrieval with an inverted index, BM25 term ranking,
  hashed-vector similarity, graph links, phrase matching, recency, pinned memories,
  metadata filters, and optional diversity ranking. It is a Supermemory-style local implementation unless
  the optional hosted API is configured.

```bash
python3 life.py status
python3 life.py morning
python3 school.py today
python3 supermemory.py stats
```

## Antigravity integrations

`antigravity.py` includes optional teacher-provider adapters, activity artifacts,
a text-only public-page check, and scheduled command jobs. Browser checks use the
public-URL fetcher, which rejects private destinations and revalidates redirects.
Automation commands are launched as argument arrays with `shell=False`; they still
run with the permissions of this operating-system account, so only register commands
you trust.

```bash
python3 antigravity.py status
python3 antigravity.py demo
python3 antigravity.py check https://example.com "Example Domain"
python3 antigravity.py artifacts
python3 antigravity.py automations list
```

## Research sources and evidence

The web-search adapter returns a bounded list of normalized HTTP(S) source leads.
Each result has a stable `SRC-...` identifier, canonical URL, host, title, and
an explicit `search_snippet_unverified` evidence status. Unsafe URL schemes,
credential-bearing URLs, local hostnames, and non-public IP literals are rejected.
Duplicate URLs are removed, and query/response sizes are bounded.

The autonomous agent carries source IDs and URLs into its completion result.
A search snippet is not proof that a claim is true: inspect the linked page with
the public URL fetcher, verify the relevant passage, and cite only source IDs
actually returned by the tool. Source IDs are provenance labels, not a guarantee
of source credibility or factual correctness.

## Evaluation

The standard battery has 12 short deterministic smoke questions. The extended public suite adds 32 items across coding, math, reasoning, knowledge, science, and instruction-following. Both are regression/smoke suites, not hidden held-out tests; neither can establish superiority over commercial systems.

```bash
# Check the scorers without contacting a model
python3 eval_battery.py --dry-run
python3 eval_battery.py --dry-run --questions eval_questions_extended.json

# Run a live provider comparison
python3 eval_battery.py --brain gguf
python3 eval_battery.py --brain groq
python3 eval_battery.py --brain all --questions eval_questions_extended.json
```

Live summaries report pass rate by category and distinguish skipped code checks from incorrect answers. Code-question answers are not executed by default. To run generated-code checks, pass `--allow-code-execution` only inside a disposable low-privilege VM/container, using providers and outputs you trust. Benchmark output is stored in private state by default. Compare models on identical prompts, tools, settings, cost/latency budgets, and a separate private held-out set; retain raw results and report failures as well as scores.
## Security

Read [SECURITY.md](SECURITY.md) before enabling trusted mode, installing packages,
registering automations, or executing generated code. Workspace restrictions are
useful guardrails, not an operating-system sandbox.


## Repository hygiene audit

The repository includes a read-only filename inventory for runtime/generated files
that may still be tracked from older versions:

```bash
python3 tools/repo_hygiene.py
```

It reports paths and categories only. It does not scan file contents for secrets,
delete files, change Git tracking, or rewrite history. Review each finding and
preserve any needed user data before planning a cleanup.
