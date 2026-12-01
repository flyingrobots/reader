# ADR 0003 — Durable receipts for inbox processing

Status: Proposed

Reader should retain an inbox processed receipt for each execution of inbox
processing. The receipt should answer which arrivals were considered, what
Reader did with each arrival, and which model attempts informed that outcome.
The underlying request and response belong in Reader's private model archive.

## Context

The inbox runner's queue survives a retry. Its current result and transcript
live in a runtime directory reused by later runs. Filed batches have durable
evidence under `activity/intake/`, while model decisions have separate
archives under `logs/llm/inbox/`. An operator cannot currently follow one
durable record from a run to every arrival, attempt and filing outcome.
See the [runner recovery contract](../inbox-runner.md#recovery-and-limits) and
[the Admin log archive](../admin-design/llm-logs.md).

## Proposed decision

Use a manifest per execution, linked by run ID to existing artifacts. Retain
a separate receipt for a retry, link it to the earlier execution and identify
the shared frozen queue. A receipt is independent of the delivery receipt,
which establishes the integrity of an arrival's original bytes. One arrival
may have several model decisions because Reader partitions large documents.
Each decision may have several attempts because providers can fail or decline.

Record the selection, each arrival's stable identity and source snapshot,
its actual disposition and reason, and any verified filing destination and
commit. Distinguish filed, deferred, skipped and unprocessed arrivals.
Record which actions the deterministic worker took, separately from what a
model proposed. Link model attempts in chronological order, including rejected
replies, fallback and timeout. A run with no model calls still has a receipt.

Each attempt should identify the provider and model, the exact prompt or
messages and schema Reader sent, the reply Reader received before parsing,
the validation outcome, and any observable tool activity. Distinguish tools
disabled by configuration, tool calls observed in an event stream, and
providers that supply no tool telemetry. Surface unavailable model identity
or response fields explicitly. Provider-internal prompts and private reasoning
are outside the receipt contract.

Display receipts in Admin's inbox history with links into the existing
LLM logs and to filed articles. Keep the receipt and artifacts in the private
vault. Persist and verify references as attempts and outcomes are recorded,
so a crash can leave a visibly incomplete receipt. Reconcile a committed
batch from its evidence when a restart finds a gap between filing and receipt
finalization. Historical archives lacking linkage should remain readable as
partial evidence.

## Alternatives and consequences

A self-contained transcript per run would simplify export, but would duplicate
potentially sensitive prompts and outputs already stored in the archive.
Reconstructing views from Git and archives on demand would avoid new writes,
but cannot recover missing identifiers and dispositions after the runtime
directory rolls over. A manifest makes these joins explicit, at the cost of
defining recovery and keeping linked artifacts available. If ordinary archive
limits cannot retain the required evidence, revisit artifact storage before
promising complete receipts.
