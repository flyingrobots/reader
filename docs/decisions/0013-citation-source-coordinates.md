# 13. Source-coordinate contract for citations

Proposed on 2026-12-20. Accepted on 2026-12-29.

## Status

Accepted for [#127](https://github.com/flyingrobots/reader/issues/127). This decision defines the contract. It does not enable a resolver, change stored annotations or migrate the index.

## Context

In `src/reader_mcp/search.py`, the SQLite `chunks` table records `(id, path, page, start_line, end_line, passage_id)`. It does not store character offsets (`start_char`, `end_char`). Meanwhile, `src/reader_mcp/annotations.py` anchors quotes using `{start, end, prefix, suffix, source_sha256}` (UTF-8 string/code-point slices verified against the exact source bytes).

Issue #127 asks to choose between two source-coordinate contracts so downstream citation and search-to-annotation flows (#128, #132, #335) share one exact, verifiable rule.

## Options evaluated

| Option | Summary | Strengths | Costs / Risks |
| --- | --- | --- | --- |
| **Option A: Bounded snap pipeline (runtime)** *(selected)* | Resolve exact character offsets `{start, end, prefix, suffix, source_sha256}` at citation time by reconstructing the selected chunk from the verified document and checking the quote inside that chunk | Zero SQLite schema migration; preserves format 2 index compatibility; reuses `Annotations.anchor()` rules; handles Markdown normalization gaps explicitly | Requires reading the target document and replaying chunk boundaries |
| **Option B: Store `start_char` and `end_char` in `chunks` (schema migration)** | Add `start_char INTEGER` and `end_char INTEGER` columns to `chunks` and record cumulative code-point offsets at index time | O(1) chunk-window character offset lookup without scanning line offsets | Breaking SQLite index migration (requires format bump and full rebuild); does not by itself resolve sub-chunk quote spans or paraphrased excerpts; still requires reading source bytes to verify `source_sha256` |

## Decision

1. **Select Option A (bounded snap pipeline) as the citation source-coordinate contract.**
   - **Scope.** Apply the Markdown source requirements of `Annotations.document()`. Return `unsupported_source` for PDFs and other unsupported formats. PDF search results retain their physical page and page-relative extracted line numbers for navigation. Those numbers cannot anchor a slice of the original PDF bytes.
   - **Version.** Require the search result’s `sha256` as `expected_sha256`. A missing digest leaves the result unverified. Compare the expected digest to SHA-256 of the source bytes read for minting. On a mismatch return `source_changed` and require a fresh search. Derive the quote from those same bytes and supply the same expected digest to `Annotations.create()` when creating an annotation.
   - **Chunk.** Replay `search.chunks()` over the document with the indexed chunking rules, tracking each window’s start and end. Select the unique window matching the original page, line range and full verbatim indexed passage. Refuse missing or ambiguous windows. Long lines can span several overlapping chunks with the same line numbers, so a line range alone cannot identify the selected chunk.
   - **Quote.** Find the exact quote wholly inside that window. Use available prefix and suffix context to disambiguate repeated matches. Return `ambiguous` for multiple remaining matches and `orphaned` for none. Never substitute normalized display text for the source.
   - **Record.** Store `{source_path, source_sha256, start, end, prefix, suffix, quote}`. Use zero-based, half-open offsets in Unicode code points of the full UTF-8 source as decoded by `Annotations.document()`. Account for a leading byte order mark stripped by search but retained by annotations. Require `text[start:end] == quote` and take up to 64 code points of context on each side.
2. **Keep the SQLite format 2 `chunks` schema unchanged for now.** No breaking index rebuild is required to unblock citation work.
3. **Allow Option B later if profiling warrants it.** Adding `start_char` / `end_char` in a future index format version remains strictly additive and compatible with Option A's citation anchor contract.

## Interchange

The work, its revision and the cited passage answer different questions. Keep them separate. Option A finds the passage. The following standards describe the result.

### Which work?

Use [CSL-JSON](https://github.com/citation-style-language/schema/blob/master/schemas/input/csl-data.json) for bibliographic data. Give each item a stable work `id` and a supported `type`. Preserve known titles, authors, publication dates and identifiers. Omit unknown optional fields. Never substitute the import date for publication or the person quoting a passage for its author. Cite the work actually consulted. A citation to a quotation in a review identifies the review and can separately credit the quoted work when verified.

Render citations from these fields with a CSL style such as Chicago, APA or MLA. BibTeX is an optional export for bibliographic data. Neither a formatted citation nor a BibTeX entry carries sufficient evidence to recreate a highlight.

### Which revision and passage?

Use the [W3C Web Annotation Data Model](https://www.w3.org/TR/annotation-model/#selectors). Link the CSL item to an Annotation whose target is a `SpecificResource`. Identify the source with an authorized revision IRI. Keep the work ID stable across revisions. Keep the SHA-256 digest of the exact original bytes alongside the target in Reader’s evidence record. A digest verifies bytes, not authorship. Where a verified historical representation date exists, a [TimeState](https://www.w3.org/TR/annotation-model/#time-state) can also describe it. Do not invent a date or use an unregistered digest field as a W3C State.

For Markdown, the target representation is the literal UTF-8 source decoded as plain text, including markup, line endings and any leading byte order mark. Never apply these offsets to rendered HTML or search snippets. Put both selectors on the same target. The quote selector carries `exact` from `quote` and both context strings. The position selector carries the full-source offsets. Reader requires both to identify the same passage. On import, reject a disagreement or a missing or mismatched digest before claiming verified evidence. Existing annotation relocation remains a separate operation.

### Example

For the synthetic source `🌱 A seed grows.`, the following CSL item and Web Annotation describe one work and the word `seed`. The emoji occupies one code point. Reader associates the item ID with the annotation ID and retains the revision digest separately.

```json
[
  {"id": "garden", "type": "article", "title": "A garden"}
]
```

```json
{
  "@context": "http://www.w3.org/ns/anno.jsonld",
  "id": "https://example.org/annotations/1",
  "type": "Annotation",
  "target": {
    "type": "SpecificResource",
    "source": "https://example.org/works/garden/revisions/1",
    "selector": [
      {"type": "TextQuoteSelector", "exact": "seed", "prefix": "🌱 A ", "suffix": " grows."},
      {"type": "TextPositionSelector", "start": 4, "end": 8}
    ]
  }
}
```

For a batch, join each annotation to its work by ID even when the two lists
arrive in different orders. This illustrative Reader evidence record binds
the two examples to the SHA-256 of the UTF-8 source above, with no trailing
newline. The example leaves the transport format open.

```json
{
  "work_id": "garden",
  "annotation_id": "https://example.org/annotations/1",
  "source_sha256": "dce06b7ba100da2db64e1760eb8b04f6600b16357ce965c8d9dc80e07d44c18f"
}
```

Keep local paths private. Export only authorized metadata, identifiers, quotations and context. A recipient without the revision and digest can display a bibliographic citation but cannot verify the passage.

## Consequences and reversibility

- **Implementation.** Issue #128 (bounded snap pipeline) and #335 (source-bound citation records) can target one verified anchor format without maintaining two competing resolvers.
- **Index compatibility.** Existing search indexes continue to work without rebuilding.
- **Reversibility.** A later index migration can cache chunk boundaries without changing the citation exchanged with another reader.
