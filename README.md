# Infinite Intelligence

Infinite Intelligence is a Python-based autonomous agent and learning/memory experiment. It combines an AI provider router, goal-driven tool use, persistent memory, a simulated life model, and a K–12 curriculum.

The life and consciousness-like components are simulations; they do not establish that the software is a human or is conscious.

## Autonomous agent

`agent.py` runs a user-supplied goal through a multi-step reasoning/tool loop. It can plan, call tools, inspect tool results, recover from errors, and save a task summary to Supermemory. Goal-driven model responses must be valid structured JSON or a supported fenced-code block; plain prose, malformed JSON, empty completion messages, and non-object tool arguments are rejected.


### Multi-role team mode

Add `--team` to run the goal through role-specialized passes: a strategist creates the sequence, a domain specialist identifies research and technical issues, a quality engineer defines verification criteria, the coordinator performs one action at a time, and an independent reviewer checks each proposed action. A proposed completion must also pass a completion audit.

```bash
python3 agent.py --team "Review this project, improve reliability, and run its tests" --steps 40
```

Team mode uses additional model calls, so it can take longer and consume more provider quota than the single-agent mode. The roles are separate prompts and review passes routed through the configured provider router; they are not guaranteed to be different models or run in parallel. Review is an additional quality check, not a security sandbox or a substitute for runtime permissions. Workspace mode remains the safer default. The selected team mode is saved in task checkpoints and restored by `--resume`.

### Start in workspace mode

```bash
export II_AGENT_MODE=workspace
export II_AGENT_WORKSPACE="$PWD/agent-workspace"
python3 agent.py --list-tools
python3 agent.py "Build a small Python utility that organizes my project files"
```

Workspace mode lets the agent manage files under `II_AGENT_WORKSPACE`. It can read, create, edit, append, and delete files there, create directories, and search the web. It does not expose arbitrary shell commands. When no path is configured, the workspace defaults to `~/.local/share/infinite-intelligence/workspace` (or `$XDG_DATA_HOME/infinite-intelligence/workspace`), outside the source repository.

### Enable trusted host tools

```bash
II_AGENT_MODE=trusted python3 agent.py "Inspect this project, run its tests, fix failures, and summarize the changes" --steps 80
```

Trusted mode exposes shell-command execution and Python package installation. Commands run with the same operating-system permissions as the account running Infinite Intelligence. That means the agent may access or change other files, install software, use network access available to that account, and run commands that have irreversible effects. Use a dedicated OS account or disposable virtual machine when granting these permissions.

The `--workspace` option chooses the working directory. In trusted mode it sets the starting directory for commands; it does **not** confine shell commands to that directory.

### Stop, status, and resume

```bash
python3 agent.py --stop
python3 agent.py --status
python3 agent.py --resume --steps 40
```

The agent takes a private process lock so two runs cannot overwrite the same task checkpoint. A second run fails cleanly while one is active. The stop switch is checked both before model calls and immediately after they return, so a stop requested during a slow model response prevents the returned tool action from executing. The agent writes an atomic checkpoint after each completed step. `--resume` restores the saved goal, workspace, mode, and recent tool results; `--steps` specifies how many additional steps to run. A new goal is rejected while a checkpoint is pending unless you explicitly pass `--discard-pending`; starting a new goal clears a stale stop request. The stop switch is checked between tool steps. On POSIX systems it is also polled during trusted shell commands, which are terminated as a process group when stopped. Other in-flight network requests are not guaranteed to be interruptible.

Checkpoints and activity logs are stored outside the repository in `~/.local/state/infinite-intelligence` (or `$XDG_STATE_HOME/infinite-intelligence`). Set `II_AGENT_STATE_DIR` to choose another location. On POSIX systems, the directory is restricted to the current user (`0700`) and state files to the current user (`0600`). Checkpoint history can contain file excerpts and tool output, so protect this directory and review what is sent to the configured AI provider.

## Runtime tools

- File operations: `read_file`, `write_file`, `append_file`, `delete_file`, `list_files`, `make_directory`.
- Research: `web_search` using the configured SearchAPI integration and `fetch_url` for public HTTP(S) pages.
- Trusted host tools: `run_command` and `install_package`.

Tool calls and compact task events are recorded in the private state directory. Tool outputs are sent back to the selected AI provider so it can reason about the result. Do not ask it to read information you do not want transmitted to that provider.

Agent file replacement is atomic and calls fsync before rename, helping preserve the previous file if a write is interrupted. Trusted shell output is streamed into a bounded 50 KB tail buffer rather than accumulated without a limit. The runner checks the stop switch while commands are running and terminates the command process group when a stop is requested on POSIX systems.

## AI provider routing

Run `python3 spark.py doctor` to inspect local model discovery and required hosted-provider configuration without making network requests or printing API keys. A reported provider configuration is not a live connectivity test.

The router supports local GGUF models plus configured hosted providers. Each running router instance tracks provider failures and latency, applying exponential cooldowns (up to five minutes) to failing providers while still probing the earliest recovery candidate if all providers are cooling down. A malformed optional teacher configuration is now reported and skipped rather than preventing other providers from starting. Hosted JSON requests use Python's standard HTTP library, enforce a response-size limit, and surface HTTP/JSON errors. Provider availability, model names, rate limits, and API credentials still determine which backends work. No API keys are bundled in this repository.

## Memory

`supermemory.py` provides a local Supermemory-style implementation with keyword/vector-like ranking, entity links, profiles, repetition strength, and forgetting. It uses local storage unless the optional hosted API is configured. Review the privacy and retention implications before enabling remote memory.

## Life simulation

`life.py` tracks simulated body state, attention, inner monologue, self-model, sleep, and episodic/semantic memory. Its documentation and output label this as a simulation, not real consciousness.

## School

`school.py` contains a PreK–Grade 12 curriculum, lessons, quizzes, remediation, and report-card generation. Promotion follows the 100%-mastery rule encoded by the project.

## Security and privacy

Read [SECURITY.md](SECURITY.md) before running trusted mode. This repository has historically contained persistent memory and state snapshots; because the repository is public, assume previously committed data may have been copied. Removing a file in a later commit does not erase Git history. Rotate any credentials that were ever committed and move live personal state to private storage.

## Development checks

```bash
python3 -m py_compile agent.py agent_runtime.py spark.py life.py school.py supermemory.py
python3 -m unittest discover -s tests -v
```

GitHub Actions runs the syntax checks and tests on pushes and pull requests.
