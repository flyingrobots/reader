# 16. Multi-agent MCP installer (`--agent codex|claude|print`)

Date: 2026-12-20

## Status

Accepted

## Context

`scripts/install.py` previously registered the Reader MCP server and skills only for Codex and exited if `codex` was absent from `PATH`. Users running Claude Code or other MCP clients had no supported installation path or ready-to-paste configuration (#455).

## Decision

1. **Repeatable `--agent` selection.** `scripts/install.py` accepts repeatable `--agent codex|claude|print`. When omitted, it auto-detects supported agents (`codex`, `claude`) on `PATH` and reports any that were skipped.
2. **Explicit confirmation before mutation.** Before changing any agent configuration or writing `.reader/config.json`, the installer prints the target agent(s), resolved vault path, and authority notice (the agent can read and write the vault, and document text may be sent to that agent's provider). Non-TTY runs require `--yes`; otherwise the installer exits non-zero without mutating anything.
3. **Preflight before writing.** Existing MCP registrations and skill symlink targets for every selected agent are validated **before** `.reader/config.json` is written or any symlink/registration is changed.
   - Codex registrations are compared by exact `transport.command` and `transport.args`.
   - Claude Code registrations are compared by exact command and `--root` argument token (never substring matching), preserving an already-matching registration and restoring the previous command if a migration `add` fails.
4. **Pure JSON stdout for `print`.** Whenever `print` is selected (alone or combined with an install target), stdout contains only the `mcpServers` JSON object; all diagnostics and summaries go to stderr.
5. **Skill ownership.** Each agent's skills live under its own config directory (`CODEX_HOME/skills` or `CLAUDE_CONFIG_DIR/skills`), symlinked only when absent, matching this checkout, or migrating this same vault with `--replace-existing`.
