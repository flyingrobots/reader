# 19. Keep debate editions in the article viewer

Date 2026-12-29

## Status

Accepted for the first live edition.

## Context

A debate has several orders worth reading. A timeline follows the publication order. A comparison groups answers by question. A profile follows one participant across rounds. The reader who switches between those orders still expects the same article, reading history, revisions, notes and speech controls.

Exports can contain a brief followed by an archive of supporting documents. A submission can repeat its argument in machine-readable form. Rendering the entire export as one article obscures the boundary between the author's work and the record of how it arrived.

## Decision

The vault holds an ordinary Markdown lead and a matching JSON manifest. The software supplies the navigation and presentation. Each view names the documents that belong there. A selection opens one document through the usual Reader route, which verifies the selected path and source digest against the manifest before applying the edition. Optional start and end markers bound a reading within that version. Rendering uses the original offsets. Article speech uses the corresponding source selection.

A reading receipt still refers to the source version. It records opening an article and cannot establish that anyone read every appendix. Comparison excerpts and editorial commentary do not independently mark the underlying documents as read.

Participants appear by seat until the reader reveals identities for this edition. This preference is a presentation choice. The original record, its metadata, speech and other library surfaces can still identify participants. Private editions require the same access controls as their sources.

## Consequences

An editor can revise an edition without shipping private debate content in Reader. When a source changes, the editor must recheck the digest, boundaries and commentary before presenting a replacement. A missing or outdated edition leaves the ordinary source available. The reader can consult the complete record outside the edition.

The existing document chat can discuss a designated council report. A voice that receives only that report cannot claim to have read every submission. Full multi-document chat needs a separate context and attribution design.

See [Debate editions](../debate-editions.md) for the manifest and verification procedure.
