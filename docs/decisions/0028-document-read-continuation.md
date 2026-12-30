# ADR 0028 — Resume a document read at the first unread character

## Context

Reader could skip several lines by advancing past the entire requested range
after returning only its first 64,000 characters. Counting extra separators
such as form feeds as line breaks also shifted reads away from search results.

## Decision

Use the index's LF boundaries for text and for each extracted PDF page.
Preserve all characters, including the CR in CRLF. A terminal LF ends the
last line without creating another one.

Return complete lines up to the line and character limits. Defer the next
line if it would overflow the page. A line longer than an empty page would
then prevent progress, so split it and return `next_line` with a zero-based
`next_offset` in Unicode code points. The [read contract](../search.md#continue-a-document-read)
accepts this offset on the next request.

## Consequences

Ordinary reads keep their response shape. Clients that follow only
`next_line` must also pass the offset to advance through an oversized line.
The index stays at format 2 because chunk boundaries and stored coordinates
are unchanged. The [pagination tests](../../tests/test_search.py) reconstruct
the source across page boundaries and compare reads with chunk coordinates.
