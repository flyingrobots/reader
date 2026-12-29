# ADR 0022. Store quote existence separately from passage coordinates

Accepted for [#335](https://github.com/flyingrobots/reader/issues/335).

A repeated quote can support an existence check while leaving the intended
passage ambiguous. Reader records those two judgments separately.

## Decision

Use `reader_mcp.citations.verify(root, source_path, source_sha256, quote)` to
check an exact quote against one revision. The annotation reader supplies
both the bytes and the literal UTF-8 text of a library Markdown file up to
4 MiB. The quote limit is 16,000 Unicode code points. The check preserves
markup, line endings and any leading byte order mark.

| Status | Meaning |
| --- | --- |
| `missing_digest` | The caller supplied no revision digest (`None`). |
| `source_changed` | The supplied lowercase SHA-256 differs from the digest of the bytes read. |
| `quote_missing` | The digest matched but the quote was empty or absent. |
| `verified` | The digest matched and the exact nonempty quote occurred at least once. |

Invalid inputs such as malformed digests, unsupported files and unsafe paths
raise errors before storage. Verification establishes neither speaker identity
nor claim truth.

## Persistence and limits

Call `save(root, message_id, source_path, source_sha256, quote)` with an
authorized message UUID. The caller owns message identity and access checks.
Reader verifies the input and returns the path of a private JSON sidecar at
`citations/<message UUID>/<record digest>.json`. Schema version 1 stores
`schema_version`, `message_id`, `source_path`, the requested `source_sha256`,
`quote` and `status`. Identical records reuse a path. A changed outcome writes
a separate record, leaving earlier evidence and message and source bytes intact.

Treat saved status as historical. Recheck before relying on it for a current
revision. No consumer runs automatically. A verified record alone cannot
identify a highlight. [ADR 0013](0013-citation-source-coordinates.md) governs
bounded passage resolution and selector interchange.
