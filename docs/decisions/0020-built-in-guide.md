# ADR 0020. Ship the Reader Guide with the web app

Date 2026-12-29. Proposed for #458.

## Context

A new reader needs instructions before the vault has a single document.
Installing a guide in each vault would add maintenance, change library
counts and cause updates to appear in Git and the weekly issue. Opening
GitHub would require a connection.

## Decision

Bundle [the guide](../guide/index.md) as Markdown in the existing web controls
and serve its screenshots as local assets. The web build records the source and
output hashes. Rebuild the controls after editing the guide. The static demo
ships the same assets and uses the same code.

Resolve known `:guide/` routes in the browser before requesting a document.
Use the document renderer, outline and read-only preview behavior. Keep
the guide out of vault APIs. Search its small set of pages locally and
display matches in a separate group. Store each opened chapter's digest in
browser storage keyed by participant and path.

## Consequences

The initial controls bundle grows by the guide text. Screenshots load with
their chapters. A changed chapter appears unread. Marks do not follow a
participant to another browser. A storage failure affects persistence only.
Guide passages have literal search, independent of library indexes and models.
The full reference remains an external link.

The worker archive keeps its 24 MiB transfer limit. It compresses shipped
scripts with an 8 MiB input limit and restores byte-identical screenshots
with a file copy. Different source and output images travel separately so a
stale build remains detectable.

## Verification

Run the guide and static demo browser suites through the [test jail](../testing.md).
See [Reader Guide](../web.md#reader-guide) for the entry points and limits.
