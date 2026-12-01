# Decisions requested — Inbox processed receipts

Round 1 of at most 3. Target: the public Reader software repository.
Receipt contents stay in the configured private vault. Baseline: `82fcf58`.
The maintainer specified durable receipts and decides the persistent format.
The local model archive change can proceed independently.

## ADR 0003 — Choose the receipt boundary

**Recommendation.** Keep one receipt per runner execution, including retries
and failures, linked by queue identity and explicit attempt references.
Read the [proposed ADR](../../docs/decisions/0003-inbox-processed-receipts.md)
for evidence, edge cases and the options comparison.

- One receipt per frozen queue would give a single filing summary, but the
  operator would need to reconstruct which attempt occurred during a failed
  execution and which happened on retry. A queue view can group linked receipts.
- One self-contained transcript per execution makes a portable export easy but
  duplicates sensitive model artifacts and makes partial writes harder to reconcile.
- Reconstructing history from the current archives and batch evidence requires
  fewer writes, but loses outcomes when the reused runtime data disappears and
  lacks stable joins from model attempts to individual arrivals.

The recommendation depends on the log archive retaining referenced artifacts.
A crash-recovery fixture that cannot reconcile committed batch evidence to
one execution would warrant revisiting the receipt boundary before shipping.

For counsel, return APPROVE, REJECT or ENHANCE. Give the strongest opposing
argument, any unsupported assumption, a concrete consequence, and the
smallest test or design change that would resolve each material uncertainty.
