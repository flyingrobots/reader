# RFC 0001 — Deterministic inbox intake and librarian judgment

Status: Proposed

Date: 2026-12-15

## Summary

Reader should make inbox filing and index maintenance reproducible, reserve
classification judgment for ambiguous arrivals, and give the librarian a way
to read and reflect after filing. The filing result should tell the operator
which arrivals were preserved and committed, which indexes are current, and
where to inspect the evidence for each decision.

## Context

The inbox runner already freezes and hashes arrivals, validates receipts,
requests bounded editorial decisions, moves intact originals, creates reading
copies and link repairs, verifies catalog and browse output, and commits the
batch. Its progress shows how many arrivals have been classified. Search
refresh remains a separate operation. The latest report, batch records, and
model archives answer different parts of the same operational question.

In one observed 20-delivery run, all deliveries filed with intact receipts in
6 minutes 30 seconds. Twenty sequential editorial calls accounted for about
4 minutes 53 seconds. This is one successful run, not a general benchmark.
It identifies a measurement target for avoiding calls when trusted policy
and supplied facts already determine the result.

[Inbox runner](../inbox-runner.md) · [Search freshness](../search.md#coverage-freshness-and-preservation) · [Proposed processed receipts](../decisions/0003-inbox-processed-receipts.md)

## Decision boundary

| Step | Responsibility | Evidence |
| --- | --- | --- |
| Select, admit, and snapshot | Runner | Hold and privacy policy, stable arrival identity, hashes, receipt validation |
| Extract explicit metadata | Runner | Checked source fields and provenance, with missing or conflicting values surfaced |
| Resolve ambiguous placement or describe a work | Bounded editorial model or librarian | Source context, policy, and a recorded reason. The runner validates the proposal |
| Preserve, file, and repair | Runner | Source hashes, verified destinations, catalog records, and derived link or reading-copy artifacts |
| Refresh and repair indexes | Runner | Committed source revision, freshness checks, and coverage results |
| Read and reflect | Librarian | Exact edition, actual reading coverage, and source-anchored observations |

Determinism concerns what follows from fixed inputs, policy, and recorded
decisions. A model suggestion gains no authority to alter source bytes,
override privacy, change policy, or mark a work as read.

## Filing decisions

Apply existing, explicitly authorized rules when trusted metadata identifies
the destination and the required catalog fields are available. Record which
rule matched and which evidence it used. Validate these decisions through
the same path as editorial proposals. A broad sender label alone cannot
establish a project, and an apparent match must yield to conflicting evidence.

Use the existing privacy-routed editorial process for ambiguity. A model may
propose a collection, descriptive title, or summary within the recorded
excerpts. Leave unsupported fields unknown where the catalog permits it.
Defer a decision for librarian review when the remaining choice is material
or safe filing is blocked. Once a librarian establishes a reusable rule, such
as a supported author alias, the runner may apply it on subsequent runs.

Start by measuring the deterministic path against representative, already
filed fixtures. Compare destination, attribution, source dates, model calls,
and elapsed time. Keep the existing editorial path for cases that the rule
cannot resolve. A reduction in calls alone does not establish catalog quality.

## Index maintenance and recovery

Keep catalog consistency and opted-in browse verification in the filing
contract. Regenerate derived indexes from verified inputs when the applicable
repair is already defined. Keep source bytes, receipts, and editable index
settings under their existing ownership. Escalate ambiguous aliases,
conflicting catalog metadata, and links with multiple plausible targets.

After each verified filing commit, enqueue search refresh through the existing
bounded index worker. Work may be coalesced if a refresh covers changes from
every queued commit. Reuse the configured index mode, resource guards, and
embedding policy. Honor an explicitly disabled index and report the reason
when an optional index is unavailable. Intake does not itself authorize a
model download or a change in indexing policy.

Track filing and index outcomes independently. For each batch, report the
filing commit and the outcome for each applicable index. A failed search
refresh after filing leaves a committed batch with search maintenance pending.
Retry the affected maintenance against the current library without moving
arrivals again or repeating editorial decisions. A stopped or partial index
build may retain verified progress, but only a successful freshness check can
clear the pending outcome. Keep work intact when shared writers or resource
guards prevent repair.

## Run progress and receipt

Build on ADR 0003's proposed per-execution receipt. Use a run ID for each
execution and link retries to the same frozen queue. Record arrival
disposition, decision method, source snapshot, verified destination, commit,
and index outcome. Link existing private artifacts for provider, model,
request, pre-validation reply, validation result, and observed tools.
Record unavailable fields explicitly. Keep sensitive artifacts under the
existing private storage and access rules.

Show the current stage and completed count, plus the current arrival and
provider when appropriate. Distinguish waiting for a model, writing and
verifying a batch, committing, and reconciling indexes. Present the same
compact status in Admin and the conversational workflow. From a deferred
arrival, the operator should be able to reach the relevant reason and any
locally retained model reply. A run with zero model calls still gets a receipt.

## Optional librarian follow-through

After a batch is committed, show the librarian what arrived and give them
the option to select a filed work or a bounded section. The librarian
opens the exact edition and records the coverage actually read. Editorial
excerpts may guide selection. Reading them supplies evidence only for those
excerpts.

A reflection may be a source-anchored comment, a short note, or a separately
authored library piece. Write when a supported observation changes a judgment,
raises a question, or makes a connection worth preserving. Attribute it to the
librarian's own voice and distinguish source claims, verification, and opinion.
Existing reading and curation rules govern any receipts. Preserve original
bytes and other participants' records.

Reflection is optional and runs outside the filing transaction. An interruption
or a decision to stop reading has no bearing on the verified filing result.
Importing the material creates neither a reading receipt nor a reflection.

[Bounded reading](../bounded-reading.md) · [Curation](../curation.md) · [Annotations](../annotations.md)

## Alternatives and trade-offs

- Keep search refresh manual. This avoids automatic background work and leaves
  an avoidable interval where a committed arrival is absent from search.
- Require the librarian to read every arrival before filing. This adds a
  subjective gate to preservation, makes large batches costly, and conflates
  filing with independent reading.
- Send every arrival through a model or remove the model entirely. The first
  spends time on decisions that established rules can make. The second loses
  judgment where the material genuinely allows several defensible outcomes.

## Acceptance and rollout

1. Connect the existing filing, model, and maintenance evidence to a durable
   run receipt. Verify successful, deferred, failed, stopped, and resumed runs
   on synthetic vaults, including a rejected local reply and a run with no
   model calls.
2. Refresh search after verified filing. Test a move and a new delivery, then
   simulate a failed or interrupted refresh and prove it can recover without
   altering the filing commit. Check that stale paths disappear when the
   refreshed index is complete.
3. Trial configured rules on a bounded fixture set. Demonstrate that explicit
   rules preserve agreed metadata and save calls. Test conflicting provenance,
   privacy routing, and source-byte preservation.
4. Expose the filed-work handoff. Verify that filing alone changes no reading
   receipts and that an optional librarian note links to the inspected edition
   with its actual coverage.

These steps can ship independently once their inputs are available. The RFC
does not establish a rollout date or authorize changing existing privacy,
resource, or publication settings.
