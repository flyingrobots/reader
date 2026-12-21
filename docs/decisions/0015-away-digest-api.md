# 15. Read-only "While you were away" digest API (`/api/away`)

Date: 2026-12-20

## Status

Accepted

## Context

Reader stores participant-specific receipts for documents and discussion items under `engagement/`. Before #462, no single request summarized everything that changed across the library since a participant's receipts.

## Decision

1. **Read-only digest endpoint.** `GET /api/away` (backed by `src/reader_mcp/away.py:build_away`) never writes files, never modifies receipts, and never marks items as read.
2. **Three grouped views.**
   - `changed`: every `document:<path>` receipt whose current file bytes differ from the recorded `version`, is deleted (`deleted: true`, strictly when the file is missing), or whose digest could not be read (`deleted: false`, `error` set — never misrepresented as deleted).
   - `replies`: threads with at least one unseen comment authored by another participant (`author != participant`).
   - `arrivals`: un-receipted works whose `arrival_time` (or file mtime) is strictly after the participant's most recent receipt timestamp (or all un-receipted works when the participant has no receipts yet).
3. **Pagination and snapshot stability.** Each group is sliced by `[offset:offset + limit]` (`1 <= limit <= 100`), with exact `totals` across the full un-sliced groups and a deterministic SHA-256 `snapshot` validated against `expected_snapshot` when supplied.
