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
| **Option A: Bounded snap pipeline (runtime)** *(recommended)* | Resolve exact character offsets `{start, end, prefix, suffix, source_sha256}` at citation time by bounding substring search strictly inside the chunk's `(start_line, end_line)` window, falling back to prefix/suffix disambiguation and refusing ambiguous matches | Zero SQLite schema migration; preserves format 2 index compatibility; reuses `Annotations.anchor()` rules; handles Markdown normalization gaps explicitly | Requires reading the target document once when minting a citation (already required to verify `source_sha256`) |
| **Option B: Store `start_char` and `end_char` in `chunks` (schema migration)** | Add `start_char INTEGER` and `end_char INTEGER` columns to `chunks` and record cumulative code-point offsets at index time | O(1) chunk-window character offset lookup without scanning line offsets | Breaking SQLite index migration (requires format bump and full rebuild); does not by itself resolve sub-chunk quote spans or paraphrased excerpts; still requires reading source bytes to verify `source_sha256` |

## Proposed decision (recommended for approval)

1. **Select Option A (bounded snap pipeline) as the citation source-coordinate contract.**
   - Every verified citation record stores `{source_path, source_sha256, start, end, prefix, suffix, quote}` matching `src/reader_mcp/annotations.py`.
   - Resolution bounds its exact substring search to the byte/code-point range corresponding to the chunk's `(start_line, end_line)` window, then disambiguates repeated phrases using `prefix` and `suffix`.
   - If the excerpt cannot be matched uniquely and verbatim (or `source_sha256` changed), minting fails closed (`ambiguous` or `orphaned` / `source_changed`) — never guessing character offsets.
2. **Keep the SQLite format 2 `chunks` schema unchanged for now.** No breaking index rebuild is required to unblock citation work.
3. **Allow Option B later if profiling warrants it.** Adding `start_char` / `end_char` in a future index format version remains strictly additive and compatible with Option A's citation anchor contract.

## Consequences and reversibility

- **Downstream unblocked:** Issue #128 (bounded snap pipeline) and #335 (source-bound citation records) can target one verified anchor format without maintaining two competing resolvers.
- **No index invalidation:** Existing search indexes continue to work without rebuilding.
- **Reversibility:** Fully reversible prior to implementing #128/#335; moving to Option B later only adds an index-time cache of the chunk window offsets.
