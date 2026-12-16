# Security notes

## Generated code

AI-generated files are untrusted input. The default behavior is to save generated output for inspection and **not execute it**. Keep `II_ALLOW_GENERATED_EXECUTION` unset in normal use.

If you intentionally enable execution, do so only in a disposable, network-restricted sandbox with no credentials, personal files, or write access to important data. The opt-in flag is not a sandbox and does not make generated code safe.

## File access

The built-in read helper is limited to the repository and rejects hidden files and known sensitive state, memory, log, key, and credential filenames. Do not treat this as a substitute for operating-system isolation.

## Public repository data

This repository has been public. Persistent memory, logs, state snapshots, and generated artifacts can contain personal or sensitive information. Keep live user data outside version control; use synthetic fixtures for tests. Removing a file in a new commit does not erase it from Git history. If secrets were ever committed, revoke/rotate them and consider history cleanup.

## API credentials

Load credentials from environment variables or a secret manager. Never commit provider keys or private configuration files. Do not print authorization headers or raw secret values in logs.

## Reporting

Before deploying, review generated files, dependency changes, and any new network integrations. Run the test suite in an isolated environment.
