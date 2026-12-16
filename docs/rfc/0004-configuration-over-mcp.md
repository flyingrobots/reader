# RFC 0004 — Reader configuration over MCP

Status: Proposed

## Summary

Give authorized agents a supported way to inspect Reader configuration and apply approved changes through MCP. Start with a configuration inventory and repository registration.

## Context

Reader MCP exposes library, delivery, discussion and curation operations. Configuration is distributed across Admin, the local CLI, vault settings, and browser preferences. Repository registration also requires pinned configuration and image approval, while runtime authentication is set up separately.

## Proposal

Publish a typed configuration catalog covering Reader-owned settings. Each entry declares its scope, current source or override, read and write support, and any setup prerequisite. Start with read-only inspection. Include an actionable status for **Run → PR** prerequisites, such as a missing registration, stale base approval, or missing container sign-in.

Add narrow mutation tools that share implementation and validation with the existing owners. For registration, expose discovery and preview, then apply only an explicitly authorized proposal bound to its repository revision, normalized configuration, approved image, and expected previous state. Return effective configuration and an audit reference. Concurrent edits and changed inputs require a fresh preview.

Keep secrets in their current stores. Expose credential readiness as status. Keep host setup, sign-in, browser-local preferences, and service changes visible in the catalog with their owning interface and authority boundary. A local or remote MCP session may only use capabilities authorized for that session. Registration does not execute a proposal.

## Alternatives and trade-offs

A generic file writer would bypass validation and leave effective configuration unclear. Mirroring every HTTP route would extend the same complexity to agents. A typed catalog plus a few named operations costs more implementation effort but gives clients stable contracts and lets the rest of the surface expand incrementally.

## Acceptance and rollout

1. Add a stdio configuration inventory and cover each supported setting with a catalog entry or an explicit interface boundary. Exercise a fixture with overrides and secret-bearing configuration.
2. Expose repository inspection and report distinct readiness failures.
3. Add approved registration through the shared validators. Verify rejection of stale previews, unauthorized writes, and unsafe values, and verify that successful reads and writes never return credential values.
4. Expand by settings family. Document parity and each intentionally restricted operation alongside the tool contract.

[Delivery and MCP](../delivery.md) · [Repositories](../topics/repositories.md) · [Managed runtime](../container-runtime.md)
