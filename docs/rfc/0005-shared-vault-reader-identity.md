# RFC 0005 — Bind shared-vault activity to human readers

Status: Proposed

## Summary

Pilot a shared vault for two trusted humans. Bind supported remote requests to a configured human identity and use that identity consistently for personal state and shared attribution.

## Context

Reader already stores several forms of state by participant label and can synchronize multiple clients using one label. A label supplied by a client is an attribution mechanism. A trusted remote ingress can provide a stronger identity for a small pilot. The pilot needs to distinguish people from AI voices and service processes.

## Proposal

Map a verified ingress identity to a stable participant ID on the server. Use that binding, with display names as presentation, for personal reading progress, bookmarks, queues, history and preferences where supported. Attribute shared discussion and chat to the authenticated identity. Keep AI and courier attribution separate. Direct local operation retains the existing trusted loopback workflow. A request through an unverified ingress cannot select a protected participant by choosing a label or header.

Define visibility as part of the pilot. The catalog and explicitly shared discussions are visible to participating humans. Personal state is scoped to its owner. Private shelf, inbox control, repository registration and coding jobs require separate operator capabilities and are out of the ordinary reading role. Use separate vaults for participants who need distinct content visibility until finer document permissions have an approved design.

Begin with an explicit legacy-label mapping and dry-run report. Preserve historical attribution and leave ambiguous labels for manual resolution. Retain the single-reader workflow, including multiple devices using the same identity. AI replies can continue using the vault's existing serial queue during the pilot.

## Alternatives and trade-offs

Separate vaults provide strong boundaries at the cost of duplicate cataloging and disconnected discussions. Full hosted account management brings enrollment, recovery, and administration beyond the needs of the pilot. Binding identities at a trusted ingress brings identity and role enforcement into scope while keeping vault sharing limited.

## Acceptance and rollout

1. Produce a state and permissions matrix before enabling remote multi-reader access. Decide explicitly how each route gets its identity, including read and write endpoints.
2. Use two synthetic human identities in one isolated vault. Verify independent reading state, persistent attribution after reload, shared chat visibility, and separate conversations on the same article.
3. Verify ordinary readers cannot access another participant's personal state or operator surfaces by supplying a different label. Test direct access and approved and unapproved ingress paths.
4. Keep the pilot opt-in and document how to return to single-reader operation while retaining preserved data.

[Engagement](../engagement.md) · [Reader Web](../web.md) · [Repositories](../topics/repositories.md)
