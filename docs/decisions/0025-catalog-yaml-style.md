# ADR 0025 — Separate catalog input validation from YAML authoring style

Status: Accepted

## Context

Intake checks the existing catalog before moving a delivery. An older article
with `tags: [evidence]` can therefore block unrelated mail if the catalog
requires every list to use block syntax. Reformatting the article would change
its bytes and could invalidate evidence tied to that edition.

## Decision

When reading existing direct catalog records and sidecars, accept inline
lists, inline mappings and quoted property names. Keep the bounded YAML
decoder, duplicate key checks, field types, envelope requirements and
identity checks. For example, `tags: [42]` still fails validation. Report
field validation errors with the metadata file, field and error type.
Omit rejected values.

Keep the style check enabled by default for authoring and for newly emitted
headers. Empty collections use `[]` and `{}` because YAML has no empty
block collection syntax. Keep strict diagnostics on protected originals. An independent
sidecar can describe those bytes without changing the source or treating
its header as a second catalog owner.

Reject competing direct and sidecar identities. Some preserved editions
share an author-supplied ID. Recognize an existing reconciliation only
when the sidecar carries a different ID, an explanation and a matching
copy of the source metadata. Keep incompatible protected-source fields
such as a numeric `kind` in the source evidence.

## Consequences

Reading a valid record does not normalize its bytes. An explicit authoring
check can still flag its formatting. A structural failure still stops the
batch before filing. Correct the catalog record and resume from the saved
checkpoint. Never rewrite a protected original to satisfy a style check.

The catalog and intake regression tests cover direct records, sidecars,
legacy envelopes and preservation during an unrelated delivery. See the
[metadata reference](../metadata.md) for the operating contract.
