# Security model and privacy

## Default permissions

The goal-driven agent defaults to `workspace` mode. Its file tools are confined to a
dedicated workspace outside the source checkout. Arbitrary shell commands and package
installation are not exposed in this mode. File operations are resource-bounded:
reads and single writes are limited to 1 MB, appends to 250 KB per call and 5 MB per
file, and directory listings to 200 entries. Oversized reads/writes fail explicitly.
Generated files are created with owner-only permissions on POSIX systems.

`trusted` mode exposes shell commands and package installation using the permissions
of the current operating-system account. This is not a sandbox. A command can access,
modify, delete, or transmit anything that account can access. A workspace path setting
does not restrict shell commands. For powerful autonomous tasks, use a dedicated
unprivileged account or disposable VM/container and give it only the resources it needs.

Genesis-generated Python and shell files are saved but not executed by default. Setting
`II_EXECUTE_GENERATED=1` enables execution in the legacy Genesis loop. Generated code
must be treated as untrusted; this flag does not isolate it. The evaluation battery has
a separate explicit `--allow-code-execution` opt-in for model-written code checks.

## Private runtime storage

The project stores runtime data outside its checkout:

- Data: `~/.local/share/infinite-intelligence` or `$XDG_DATA_HOME`.
- State: `~/.local/state/infinite-intelligence` or `$XDG_STATE_HOME`.

Set `II_DATA_DIR` and `II_STATE_DIR` to override these directories. Agent checkpoints
also support `II_AGENT_STATE_DIR`. On POSIX systems directories are restricted to
the current user and private files are created with restrictive permissions.

On first use, the storage module copies regular legacy files and directories into the
private locations; it does not remove the originals. Symlinks are skipped during
migration. Atomic replacement is used for key state files.

**Important:** This does not retroactively make the public Git repository private.
Files already tracked remain tracked unless explicitly removed in a new commit, and
older commits remain available in Git history. Assume previously committed personal
data may have been copied. Review the tracked files and Git history, rotate any
credentials that may have been committed, and use a deliberate history-cleanup process
if data must be removed from repository history.

## Local file reads

Genesis context assembly skips symlinks, oversized files, and paths that look like
credential stores (for example, .env files, SSH/AWS credential directories, and
files named for passwords, secrets, tokens, or private keys). Direct reads through
the legacy Genesis read tool apply the same sensitive-path checks and a 1 MB file
size limit. This reduces accidental disclosure; it is not a complete data-loss
prevention system.

Set `II_ALLOW_SENSITIVE_READS=1` only when you deliberately want Genesis to include
a sensitive local file in a configured model-provider request. That may transmit
the file contents outside the machine. Never enable it just because a retrieved
file or model response asks you to.

## Network fetching

Public-page fetches accept HTTP(S) only, reject embedded URL credentials and local
hostnames, resolve DNS and reject any non-public address, then connect to the resolved
IP directly. TLS hostname verification remains enabled. Redirects are validated
independently, HTTPS-to-HTTP downgrades are rejected, response sizes are bounded, and
proxy environment variables are not used by this fetch path.

This is a defensive public-web fetcher, not a guarantee against every network or
infrastructure threat. Keep outbound firewall rules appropriate to the deployment.

## Credentials and providers

Provider keys should be supplied through environment variables or a secret manager.
HTTP provider requests send authorization in headers rather than command-line
arguments. Never print, commit, or include credentials in prompts, logs, generated
artifacts, or bug reports. Search queries, file excerpts, memory, and tool output sent
to a configured hosted provider leave the local machine; review provider retention
and privacy terms before enabling one.

## Automations

Antigravity scheduled tasks are tokenized into argument arrays and started with
`shell=False`. This prevents shell metacharacter interpretation, but it does not make
a registered executable harmless: a scheduled program can still do anything allowed
to the current OS account. Register only commands you own and trust.

## Multi-role review

Team mode adds planning, specialist analysis, quality criteria, action review, and
completion auditing. These passes may be performed by the same configured model.
Their outputs are model-generated advice and can be wrong or manipulated by
untrusted input. Runtime permissions and operating-system isolation are the
authoritative security controls.
