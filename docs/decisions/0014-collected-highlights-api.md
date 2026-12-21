# 14. Read-only collected highlights API (`/api/highlights`)

Date: 2026-12-20

## Status

Accepted

## Context

Highlights, warnings, and comments are stored per thread under `annotations/`. Before #466, no single request returned all passages highlighted by one participant across the library for filtering, grouping, and paging.

## Decision

1. **Read-only collection endpoint.** `GET /api/highlights` (backed by `WebLibrary.highlights(...)`) never writes files, never modifies receipts, and never marks threads as read.
2. **Participant visibility.** By default only threads started by `participant` (`thread.owner == participant`) and that participant's own comments are returned. Setting `include_others=true` includes threads started by other participants and all comments in each thread.
3. **Work resolution.** Metadata (`title`, `projects`) is resolved through the existing `WorkIndex(works).known(document_path)` mapping so highlights on reading copies, catalog notes, and bundle members resolve to their work.
4. **Filtering and ordering.**
   - Supports `path`/`document`, `project`, `kind` (`highlight` or `warning`), `since`, `until`, and `order` (`newest`, `oldest`, `document`).
   - Date-only filters (`YYYY-MM-DD`) compare calendar-date prefixes; full ISO-8601 timestamps are parsed and compared as UTC instants so equivalent representations (`Z` vs `+00:00`) match identically.
   - `updated_at` reflects the latest comment timestamp when comments exist (falling back to `thread.updated_at` or `created_at`).
5. **Lazy page-scoped source loading.** Filtering, sorting, SHA-256 snapshot computation (`[[id, revision], ...]`), `expected_snapshot` validation, and `[offset:offset + limit]` slicing all happen **before** reading source file bytes. Source bytes are loaded only for the returned page to compute `anchor_status` (`exact`, `relocated`, `ambiguous`, `orphaned`, or `missing`) and `heading` (nearest preceding ATX heading outside fenced code blocks).
