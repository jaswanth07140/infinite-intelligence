# Security, permissions, and privacy

Infinite Intelligence has two runtime modes. Choose deliberately.

## Workspace mode (default)

Set `II_AGENT_MODE=workspace` to use the restricted file tools. `II_AGENT_WORKSPACE` selects the allowed directory; when unset, the default is `~/.local/share/infinite-intelligence/workspace` (or `$XDG_DATA_HOME/infinite-intelligence/workspace`), outside the source repository. Paths resolving outside that directory are rejected. Arbitrary shell commands and package installation are not exposed in this mode.

## Private runtime state

Task checkpoints, the stop switch, and activity logs are stored under `~/.local/state/infinite-intelligence` (or `$XDG_STATE_HOME/infinite-intelligence`); override this with `II_AGENT_STATE_DIR`. On POSIX systems the directory is set to mode `0700` and files to `0600`. Checkpoints retain recent tool results to support resume, and may include private file excerpts. Keep this directory private. A checkpoint is written after each completed tool step; if the process dies during a tool call, that call may be repeated on resume, so tools that make external changes should be designed to be idempotent.

## Trusted mode

Set `II_AGENT_MODE=trusted` or pass `--mode trusted` to `agent.py`. Trusted mode exposes `run_command` and `install_package`, and file tools may operate on paths accessible to the current operating-system account.

This is intentionally powerful. It is **not a sandbox**. A model-generated command can delete files, overwrite source code, install software, launch network requests, access local credentials, or make other changes available to that OS account. The workspace setting only chooses the command's starting directory; shell commands are not confined to it.

For broad autonomy without risking your everyday account, run Infinite Intelligence under a dedicated low-privilege OS account or inside a disposable virtual machine/container. Give that environment only the files, network access, and credentials it needs. This uses operating-system isolation rather than pretending Python code can securely sandbox itself.

## Autonomous operation

`agent.py` runs one task at a time per state directory, using an operating-system file lock that is released automatically if the process exits. A second run cannot overwrite the active task checkpoint. It checks the shared `KILL` stop switch before model calls and after a model response, before executing any returned action. A long-running shell command is subject to its execution timeout; the stop switch is not an instantaneous kill signal for every child process.

Public webpage retrieval resolves each host, rejects private/local IP answers, and connects directly to the validated IP instead of performing a second DNS lookup. Redirect destinations are independently validated, HTTPS-to-HTTP downgrades are rejected, and redirects are limited to five. Trusted shell commands use the host network permissions. Trusted command output is bounded to a 50 KB tail buffer, and the stop switch is polled while a command is executing so the runner can terminate its process group on POSIX. Tool results are returned to the active model provider so it can reason about them. Search queries, file contents read by the agent, command output, and task context may therefore be transmitted to the AI provider configured by the project. Do not grant access to data you do not want sent to that provider. Remote Supermemory is optional; configure it only after reviewing its privacy and retention terms.

## Public repository data

The project has contained persistent memory, life state, learning logs, and other personal data in a public Git repository. Assume committed data may have been copied. Deleting a file in a new commit does not erase historical copies. Move live state to private storage, rotate any credentials that may have been committed, and review Git history before using this repository with real personal data.

## Model response handling

Goal-driven agent calls reject unstructured prose and malformed JSON; only supported structured actions, completion summaries, or explicitly fenced code are accepted. The legacy spark generation path remains permissive for compatibility. This reduces accidental execution of malformed model output, but does not make model-generated code safe to run in trusted mode.

## Provider availability

An incomplete optional teacher configuration is skipped so fallback providers can still initialize. Hosted provider responses are capped at 2 MB and parsed as JSON; HTTP errors are surfaced without printing authorization headers. This does not guarantee a provider is online or that its models remain available.

## Credentials

Use environment variables or a secret manager. Never commit provider keys, private configuration files, passwords, or tokens. Avoid logging authorization headers and raw secret values.

Workspace file replacement uses a temporary file, flushes and fsyncs it, and atomically renames it into place. This helps prevent interrupted writes from leaving a partially written target file on supported local filesystems.

## Intended use

Use trusted mode only on systems and accounts you own or are authorized to administer. Do not use the agent to access third-party systems, accounts, or data without permission.

## Multi-role review

Optional team mode adds strategist, domain-specialist, quality-engineering, coordinator, action-review, and completion-audit passes. These are model-generated reviews, not hard authorization controls. A reviewer can be mistaken or manipulated by untrusted content. Workspace path restrictions and the operating-system permissions of the running account remain the actual access boundaries. Team mode does not make trusted mode safe to run against an everyday account.
