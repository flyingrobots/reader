# 13. Source-coordinate contract for citations

Date: 2026-12-20

## Status

Proposed (pending maintainer decision for [flyingrobots/reader#127](https://github.com/flyingrobots/reader/issues/127); no schema migration or runtime change is enabled)

## Context

In `src/reader_mcp/search.py`, the SQLite `chunks` table records `(id, path, page, start_line, end_line, passage_id)`. It does not store character offsets (`start_char`, `end_char`). Meanwhile, `src/reader_mcp/annotations.py` anchors quotes using `{start, end, prefix, suffix, source_sha256}` (UTF-8 string/code-point slices verified against the exact source bytes).

Issue #127 asks to choose between two source-coordinate contracts so downstream citation and search-to-annotation flows (#128, #132, #335) share one exact, verifiable rule.

## Options evaluated

| Option | Summary | Strengths | Costs / Risks |
| --- | --- | --- | --- |
| **Option A: Bounded snap pipeline (runtime)** *(recommended)* | Resolve exact character offsets `{start, end, prefix, suffix, source_sha256}` at citation time by reconstructing the selected chunk from the verified document and checking the quote inside that chunk | Zero SQLite schema migration; preserves format 2 index compatibility; reuses `Annotations.anchor()` rules; handles Markdown normalization gaps explicitly | Requires reading the target document and replaying chunk boundaries |
| **Option B: Store `start_char` and `end_char` in `chunks` (schema migration)** | Add `start_char INTEGER` and `end_char INTEGER` columns to `chunks` and record cumulative code-point offsets at index time | O(1) chunk-window character offset lookup without scanning line offsets | Breaking SQLite index migration (requires format bump and full rebuild); does not by itself resolve sub-chunk quote spans or paraphrased excerpts; still requires reading source bytes to verify `source_sha256` |

## Proposed decision (recommended for approval)

1. **Select Option A (bounded snap pipeline) as the citation source-coordinate contract.**
   - **Scope.** Apply the Markdown source requirements of `Annotations.document()`. Return `unsupported_source` for PDFs and other unsupported formats. PDF search results retain their physical page and page-relative extracted line numbers for navigation. Those numbers cannot anchor a slice of the original PDF bytes.
   - **Version.** Require the search result’s `sha256` as `expected_sha256`. A missing digest leaves the result unverified. Compare the expected digest to SHA-256 of the source bytes read for minting. On a mismatch return `source_changed` and require a fresh search. Derive the quote from those same bytes and supply the same expected digest to `Annotations.create()` when creating an annotation.
   - **Chunk.** Replay `search.chunks()` over the document with the indexed chunking rules, tracking each window’s start and end. Select the unique window matching the original page, line range and full verbatim indexed passage. Refuse missing or ambiguous windows. Long lines can span several overlapping chunks with the same line numbers, so a line range alone cannot identify the selected chunk.
   - **Quote.** Find the exact quote wholly inside that window. Use available prefix and suffix context to disambiguate repeated matches. Return `ambiguous` for multiple remaining matches and `orphaned` for none. Never substitute normalized display text for the source.
   - **Record.** Store `{source_path, source_sha256, start, end, prefix, suffix, quote}`. Use zero-based, half-open offsets in Unicode code points of the full UTF-8 source as decoded by `Annotations.document()`. Account for a leading byte order mark stripped by search but retained by annotations. Require `text[start:end] == quote` and take up to 64 code points of context on each side.
2. **Keep the SQLite format 2 `chunks` schema unchanged for now.** No breaking index rebuild is required to unblock citation work.
3. **Allow Option B later if profiling warrants it.** Adding `start_char` / `end_char` in a future index format version remains strictly additive and compatible with Option A's citation anchor contract.

## Consequences and reversibility

- **If accepted:** Issue #128 (bounded snap pipeline) and #335 (source-bound citation records) can target one verified anchor format without maintaining two competing resolvers.
- **No index invalidation:** Existing search indexes continue to work without rebuilding.
- **Reversibility:** Fully reversible prior to implementing #128/#335; moving to Option B later only adds an index-time cache of the chunk window offsets.
