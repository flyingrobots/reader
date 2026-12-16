# RFC 0002 — Article provenance and edition-bound citations

Status: Proposed

## Summary

Show the dates and edition of the work being read. Make citations open the passage they originally named, or explain why that passage cannot be verified.

## Context

Reader preserves originals, reading copies, and historical editions. The catalog already carries source and filing dates in many cases, and a delivery receipt may also carry an arrival timestamp. These describe different events. The local article-date implementation is a useful starting point, while the citation coordinate decision is tracked in [#127](https://github.com/flyingrobots/reader/issues/127).

## Proposal

Project provenance from the original, catalog, and delivery receipt into typed fields. Show **Written** and **Added to library** independently wherever Reader opens an article, including paged views, split panes, and historical editions. Keep date-only values on the stated day, preserve the precision of timestamps, and label receipt time **Received** when it is shown. Missing dates remain absent. A reading copy inherits the source date and filing context of its original while identifying itself as a derivative.

Every newly verified citation should carry an edition identifier, source hash, and the coordinate type selected under #127. For text, the contract must identify which representation offsets refer to. For PDFs, identify the page and extraction revision where available. On open, verify the edition and coordinates before highlighting. When verification fails, keep the quote and give the reader an explicit unavailable or ambiguous state. A matching passage in a newer edition can be offered as a separate link.

## Alternatives and trade-offs

Path-only citations are portable but can silently move when a document changes. Immutable coordinates need more metadata and may fail if the edition was removed. A source hash and retained quote make failure inspectable without pretending that similar text proves identical provenance.

## Acceptance and rollout

1. Verify dates from supplied source and catalog fixtures in scroll, paged, split and historical article views. Cover missing values, distinct received and filed dates, and at least two time zones.
2. Decide the coordinate contract under #127, then verify citations to repeated text, reading copies, historical editions, and removed sources. A duplicate match must never silently retarget a citation.
3. Retain legacy citation links and mark their verification limits. Adopt the new record format additively.

[Metadata](../metadata.md) · [Search coordinates](../search.md#matching-and-source-coordinates) · [Annotations](../annotations.md)
