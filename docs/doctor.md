# `reader doctor`

`reader doctor` reports the state of each program and optional part that Reader uses, before the server
starts. Each check says what it looked for, what the part enables and how to repair it. The command only
observes: it starts no server, writes no file and opens no network connection.

```sh
uv run reader --root "${READER_ROOT:?set READER_ROOT first}" doctor
```

The output below is from a new vault on a Mac with no agent CLI and no companion installed. It is abridged:
each line is cut after the detail, where the full line continues with `Enables:` and `Repair:`, six similar
lines are left out, and the vault folder is shown as `/example/vault`.

```text
ok             python               Python: Version 3.14.7 at /example/reader/.venv/bin/python runs Reader; it needs 3.11 or newer.
ok             uv                   uv: uv 0.13.10 (Homebrew 2026-11-24 aarch64-apple-darwin) at /opt/homebrew/bin/uv.
ok             git                  Git: git version 2.54.0 (Apple Git-157) at /usr/bin/git.
recommended    git-identity         Git identity: Ran `git config --get` for user.name and user.email in the vault: user.name and user.email not set.
ok             vault                Vault: /example/vault has a library/ folder.
ok             vault-permissions    Vault permissions: This user can read, write and list /example/vault.
ok             disk                 Free disk space: 121.2 GiB free on the vault's disk; a companion install needs 5 GiB.
not_configured cli-claude           Claude Code: Looked for `claude` on PATH and in the usual install folders; not found.
Reader is ready to use, with 1 maintenance recommendation and 7 optional parts not configured.
```

The last line is the summary. An installation with no AI part is healthy: optional parts that you did not
set up are counted, and Reader is still ready to use.

## States and exit status

| State | Meaning | Exit status |
| --- | --- | --- |
| `ok` | The part is present and works. | 0 |
| `recommended` | Reader works. Maintenance would help, for example a companion that is too old or a daemon that is not running. | 0 |
| `not_configured` | An optional part that is not set up. Its feature is off and nothing else is affected. | 0 |
| `problem` | A required part is missing or broken. | 1 |

The exit status is 1 only when at least one check is a `problem`. Only the required checks can be a
`problem`: `python`, `uv`, `git`, `vault` and `vault-permissions`.

## Checks

The identifiers are stable: a release does not rename or reuse one.

| Identifier | Looks at | States |
| --- | --- | --- |
| `python` | The version of the Python that runs Reader; 3.11 or newer is required | `ok`, `problem` |
| `uv` | `uv` on `PATH`, and that `uv --version` answers | `ok`, `problem` |
| `git` | `git` on `PATH`, and that `git --version` answers | `ok`, `problem` |
| `git-identity` | `git config --get user.name` and `user.email`, run in the vault | `ok`, `recommended` |
| `vault` | The folder from `--root` or `READER_ROOT`, and its real `library/` folder | `ok`, `problem` |
| `vault-permissions` | That this user can read, write and list the vault folder | `ok`, `problem` |
| `disk` | Free space on the vault's disk; below 5 GiB a companion install does not start | `ok`, `recommended` |
| `cli-claude`, `cli-codex`, `cli-agy` | The agent CLI on `PATH` or in the usual install folders. `cli-codex` also runs the inbox runner | `ok`, `not_configured` |
| `companion-ai-tts`, `companion-colorful`, `companion-wide-md`, `companion-git-locks` | The same probe as [Reader Admin: Companions](web.md#reader-admin-companions) | `ok`, `recommended`, `not_configured` |

A check that depends on a failed check is left out. Without a usable vault folder, the report stops after
`vault`. When `git` is a `problem`, `git-identity` is left out.

Companion states come from Reader Admin: *Installed* or *Running* is `ok`, *Not found* is `not_configured`,
and every other state (*Too old*, *Needs reinstall*, *Daemon not running*, *Store unavailable*) is
`recommended`. The detail carries the companion's own message.

## What the command runs

- `uv --version`, `git --version` and `git config --get`. Each has a deadline of 5 seconds, after which its
  process group is stopped and the check reports that the program did not answer.
- `colorful --version` and `git-locks version` when those companions are found, each with a timeout of 5
  seconds.
- One status request to the AI-TTS daemon on its local Unix socket, when the socket exists.

It runs no agent CLI: for `cli-*` it only looks for an executable file.

## JSON output

`reader doctor --json` prints the same data as one JSON object. `version` is the schema version, now `1`.
It changes only when a field is removed or changes meaning; new fields and new checks do not change it.

| Field | Type | Meaning |
| --- | --- | --- |
| `version` | integer | Schema version |
| `ready` | boolean | `true` when no check is a `problem` |
| `summary.ok`, `summary.recommended`, `summary.not_configured`, `summary.problem` | integer | The number of checks in each state |
| `summary.text` | string | The summary line |
| `checks[]` | array | The checks, in the order of the table above |
| `checks[].id` | string | Stable identifier |
| `checks[].name` | string | Display name |
| `checks[].state` | string | `ok`, `recommended`, `not_configured` or `problem` |
| `checks[].detail` | string | What was looked for and what was found |
| `checks[].enables` | string | What the part enables |
| `checks[].repair` | string | One repair instruction: a command or a page |

```json
{
  "version": 1,
  "ready": true,
  "summary": {
    "ok": 6,
    "recommended": 1,
    "not_configured": 7,
    "problem": 0,
    "text": "Reader is ready to use, with 1 maintenance recommendation and 7 optional parts not configured."
  },
  "checks": [
    {
      "id": "uv",
      "name": "uv",
      "state": "ok",
      "detail": "uv 0.13.10 (Homebrew 2026-11-24 aarch64-apple-darwin) at /opt/homebrew/bin/uv.",
      "enables": "Installing and updating Reader and its Python packages.",
      "repair": "Install uv: https://docs.astral.sh/uv/"
    }
  ]
}
```

This example is abridged to one of its 14 checks.

## Limits

- `python` reports the interpreter that runs the command. A `python3` on `PATH` that is too old does not
  appear, because uv gives Reader its own interpreter.
- `doctor` does not repair or install anything, and does not check the Obsidian plugin.
- It does not yet check the configured port, the inbox, the search index and embedding model, or the local
  model address.
