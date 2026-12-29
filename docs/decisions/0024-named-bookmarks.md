# ADR 0024 — Keep the original place of a named bookmark

Status: Accepted for #464

## Context

A reader can save two places in the same block with different labels. Automatic
progress changes as the reader moves. A letter mark stays on one device and a
highlight shares the passage with other readers.

## Decision

Keep named bookmarks in a separate schema 1 vault file per participant under
`named-bookmarks/<participant-sha256>.json`. Reuse the automatic position
writer's lock, limits and atomic replacement. Key each item by UUID and store
its path, source SHA-256, creation time, label and optional PDF page or source
anchor. Only the label can change. A whole-document bookmark has neither page
nor anchor and uses the latest automatic position when opened.

The active Python HTTP adapter owns `POST /api/named-bookmarks` until the
[server port](../port/plan.md) reaches reading positions. The client sends
`participant`, `path`, `source_sha256` and an action. Use `list` to resolve the
document's bookmarks, `add` with a label and one of `whole: true`, `pdf_page`
or Unicode code-point offsets `start` and `end` (exclusive), and `rename` or
`delete` with an item ID. Mutations reject stale editions. The server derives
quotes and context from verified source bytes. The response adds a transient
location to each item. The annotation matcher resolves text in newer editions.

## Consequences

A lost quote remains available. A changed PDF cannot prove page identity.
Returning to an older text depends on an exact hash match in vault history.
Participant selection provides the same separation as reading positions. It
does not authenticate a person. The vault files contain private labels and
source excerpts. No cross-device transport or library-wide page is added.
