# ADR 0006 — Recommend read-only starter voices

Status: Accepted

## Context

Reader can run an AI voice to answer a question about an article. Each voice starts its own provider CLI with the local `voices.json` configuration. A first-time reader should be able to start a conversation without giving a voice permission to write files, run arbitrary commands, or create commits.

## Decision

Recommend `templates/voices.read-only.json` for first setup. The template limits Claude to its Read tool, disables unconfigured MCP servers, and denies prompts that would require interactive permission. It runs Codex with its read-only sandbox and disables approval escalation. The template includes providers with a supported restricted invocation. Other voice configurations remain explicit operator choices.

The template governs Reader's invocation. Provider tooling and its enforcement remain part of the trust boundary. A read-only voice can still read material made available to it and may send prompt context to its configured provider. For sensitive holdings, follow the existing vault and provider privacy rules.

## Alternatives and consequences

An empty registry would avoid starting a voice until the operator configures one, but leaves first-time chat setup to each installation. Recommending the full example would make write-capable workflows easier to start and grant authority many readers do not need. The restricted starter favors article discussion. Operators who need another capability must choose and review a different configuration.

The registry test covers the shipped arguments and lack of write or commit authority. Runtime behavior still depends on the installed provider CLI and its configuration.

[Voice setup](../web.md#voices-and-chat)
