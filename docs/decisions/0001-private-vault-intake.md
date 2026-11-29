# ADR 0001: Preserve private submissions and repair catalog metadata

Date: 2026-11-28

Status: Accepted; source-date projection implemented. Private-label filing and
cloud-consent changes remain pending.

Reader will file user-submitted material in the user's private vault without
requiring a second approval merely because the material says “confidential,”
“internal,” or “private.” It will repair unambiguous date formatting in derived
catalog metadata and report a warning, while preserving supplied bytes.
Permission to send content to a cloud model remains a separate decision.

This record explains the decision for Reader users and implementers. Only the
source-date portion is implemented; the other behavior below remains proposed.
The accepted decision was approved by the
maintainer; this agent-written document still needs human editorial review.

## Context

Intake can currently defer a useful document for reasons unrelated to whether
Reader can preserve it. A timestamp in a date-only field can fail catalog
validation. A filing model can interpret an internal-use label as a reason to
refuse filing, even when the user deliberately submitted the document to their
private vault. Repeating the same request does not resolve either cause.

At code baseline `8029290a0d976a2a135d942da8185b6482b1aa6f`,
[`catalog_refusal`](../../src/reader_mcp/intake.py) runs the catalog planner
before filing and converts its validation errors into deferrals.
[`CalendarDate`](../../src/reader_mcp/metadata.py) requires calendar dates.
The editorial prompt in `model_call` broadly permits deferral for insufficient
evidence, without explaining private-vault filing authorization.

Reader already separates [source-preserving delivery](../delivery.md) from
[model routing and per-arrival choices](../inbox-runner.md#the-model-order).
This decision applies that separation consistently. Filing a document does
not publish it or establish that its claims are true.

## Decision

### Repair derived dates without rewriting sources

For date-only catalog fields, accept an unambiguous ISO timestamp and derive
the calendar date as written, without converting time zones. Preserve the
original value in metadata provenance and report which field changed, its
original value, its normalized value and the reason.

Illustrative conversion: `2026-04-15T23:30:00-07:00` becomes `2026-04-15`,
even though conversion to UTC would change the date. This is a catalog
projection, not a correction to the source's chronology.

If an optional source date is ambiguous or invalid, retain the raw value in
provenance, leave the normalized date unknown and warn. Do not invent a date
or reject an otherwise preservable document for that reason. Reader-generated
required dates still need valid values. Other schema and integrity failures
remain subject to their existing checks.

Repairs belong in Reader-owned metadata sidecars. The supplied document,
attachments and delivery receipt remain byte-for-byte unchanged. Preview,
filing and subsequent catalog validation must use the same normalization
rules so a successful preview cannot fail on the same date during filing.

### Treat submission as permission to file privately

A user submitting material to their private vault authorizes its ordinary
filing and discovery there. Keep source sensitivity labels and expose them
through a nonblocking notice. Do not ask the user to reconfirm that choice
solely because the document says “confidential” or “internal.”

A private Reader activity record is ordinary vault material. The word
“private” alone warrants neither a warning nor a deferral. Private browse
navigation is part of filing, not evidence of external publication.

The application supplies the filing model with this trusted destination and
authorization context. Source prose remains untrusted catalog material; it
cannot grant permissions, change routing or authorize commands. Missing
authorship or uncertain claims should be represented accurately, rather than
treated as missing permission to preserve the work.

This decision covers a user-controlled private vault. It does not grant
permission to publish, push, acquire other documents, or move material into a
shared destination with a different audience. A source producer's independent
restrictions on export into Reader remain outside this filing decision.

### Decide cloud processing before transmission

Permission to store a document privately is not permission to send its
contents to an external model. Preserve explicit privacy settings and
previously recorded routing choices; do not infer cloud consent from submission.

When cloud processing would require additional consent, the browser should
offer **Process locally**, **Allow cloud processing for this arrival**, and
**Leave pending**. These are proposed interaction labels, not claims about
currently available controls. Use the existing per-arrival choice mechanism
where possible, keep receipts unchanged and record the scope of consent.
An already authorized routing choice should not trigger repeated confirmation.

The decision must occur before any disallowed provider receives an excerpt,
including during fallback. A cloud model cannot be used to decide whether it
was permitted to receive the document. If local processing is selected but
unavailable, retain the arrival and report that operational blocker.

## Alternatives and consequences

- Rejecting repairable date formats preserves schema strictness at the cost
  of preventing archival intake. Sidecar normalization preserves both a valid
  catalog and the exact source.
- Rewriting source frontmatter makes validation convenient but destroys the
  delivered evidence and breaks receipt hashes. It is rejected.
- Confirming every sensitivity label repeatedly asks users to authorize
  filing they already requested. Visible labels retain useful context with
  less interruption.
- Treating private submission as blanket cloud consent crosses a different
  boundary. Confirmation is useful at that boundary when authorization is
  absent, not after the transmission has happened.

The trade-off is that catalog metadata may intentionally differ from source
frontmatter. Warnings and retained raw values make that difference inspectable.
Sensitivity notices describe the source; they are not access controls or a
guarantee that an installation is private. Implementers must not substitute an
LLM's judgment for the application's destination and routing policy.

## Implementation acceptance

The source-date portion is implemented by
[`source_dates.py`](../../src/reader_mcp/source_dates.py) through the catalog
planner used by preview and filing. Regression evidence lives in
[`test_catalog_preserved_invalid.py`](../../tests/test_catalog_preserved_invalid.py)
and `test_source_date_repairs_file_with_receipt_and_report_warning` in
[`test_intake.py`](../../tests/test_intake.py). These cover acceptance items 1–2;
items 3–5 remain outside this implementation. The current date contract is in
[metadata reference](../metadata.md#source-date-projection).

Use synthetic fixtures; do not copy private submissions into public tests.

1. A timestamp-bearing arrival files successfully, reports the normalization
   warning, passes catalog validation and retains identical payload and receipt
   hashes. Include an offset where conversion to UTC would change the date.
2. An ambiguous optional source date remains unknown, retains its raw value
   and warns without blocking filing. Already valid dates remain unchanged.
3. Confidential or internal labels do not alone cause private-filing deferral;
   source labels remain visible. Private Reader activity records file normally.
4. Disallowed cloud providers receive no content before consent, including
   fallback paths. Local-only selection and missing-local-model behavior are
   verified. Existing consent is reused only within its recorded scope.
5. Browser choices persist across retries without modifying receipts. Integrity,
   path-safety and explicit hold checks continue to block unsafe operations.
6. Update operating documentation when these behaviors ship. Link the
   implementation evidence from this record and update its implementation
   status; accepting this ADR alone satisfies none of these checks.
