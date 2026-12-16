# ADR 0005: Vault resolution order

Date: 2026-12-07

Status: Accepted; implemented.

A `reader` command finds its vault from `--root`, then `READER_ROOT`, then a
user-level default, then the code checkout's binding. This agent-written
record still needs human editorial review.

## Context

`reader` accepted only `--root` and `READER_ROOT`. A user who installed the
package without a code checkout had to type `--root` on every command. Skill
helpers (`scripts/reader_paths.py`) had their own order: `READER_ROOT`, the
checkout's `.reader/config.json` written by `scripts/install.py`, then the
installed service's vault. The CLI never read the checkout file.

## Decision

The CLI takes the vault from the first of these that names one:

1. `--root`
2. `READER_ROOT`
3. the user-level default: `{"vault": PATH}` in `config.json` in the user's
   settings directory
4. `.reader/config.json` in the checkout the CLI runs from

Skill helpers use the same order without `--root`, followed by the service's
vault. The existing sources keep their relative order, so a setup with no
user-level default selects the vault it selected before.

The settings directory is `READER_CONFIG_DIR`, else `XDG_CONFIG_HOME/reader`
when that variable is an absolute path, else
`~/Library/Application Support/Reader` on macOS and `~/.config/reader`
elsewhere. `reader config vault PATH` writes the default and
`reader config vault` prints the vault and the rule that selected it. Other
code records the default through `record_default()` in
`src/reader_mcp/vault_config.py`.

A default that names a missing directory stops the command. The stored path
is absolute but unresolved, so a symbolic link is followed at each use. The
settings file is a JSON object; `record_default()` keeps keys it doesn't know
and refuses to overwrite a file it can't parse.

## Alternatives

- Search parent directories for a vault. Rejected: a command run in another
  repository would select the wrong vault.
- A hidden file in the home directory only. Rejected: it ignores the
  platform's configuration directory.
- Put the checkout binding ahead of the user-level default, as the more
  specific setting. Rejected for now: one order for the package and for a
  checkout is easier to explain, and `reader config vault` shows which rule
  won.
- Fall through to the next rule when the default's directory is missing.
  Rejected: the command would silently use a different vault.

## Consequences

- A user-level default overrides a checkout's binding, for the CLI and for
  skill helpers. Before this, helpers in a bound checkout always used that
  binding unless `READER_ROOT` was set.
- A `reader` command run from a bound checkout without `--root` now uses the
  bound vault where it used to stop. The test sandbox therefore refuses reads
  of the vault a checkout is bound to.
- `scripts/reader_service.py install` still chooses its vault from `--vault`,
  `READER_ROOT`, its previous record and the checkout binding. It doesn't
  read the user-level default.
- The file holds one vault. Named vaults would add keys beside `vault`.
- The TypeScript CLI must implement the same order and file
  ([port plan](../port/plan.md)).
