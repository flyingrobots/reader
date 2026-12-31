# 30. File completed submissions through the existing supervisor

## Decision

The operator can enable automatic filing on one Reader web service per vault.
A service with `READER_AUTOFILE=1` checks for completed deliveries every ten
seconds. All other installations keep manual filing. A courier needs no filing
permission and can still obtain a receipt while the service is offline.

A directory change alone cannot distinguish a complete submission from an
attachment still being copied. Reader therefore selects only eligible, intact
UUID bundles whose receipt describes the submitted payload. Raw drops, legacy drop-box entries and upload-only token deliveries remain
manual. The consumer requests up to 64 specific arrivals at a time. The
supervisor rechecks admission under the existing run lock. It honors holds,
claims, privacy decisions, provider order and the usual validation and commit
steps. A later delivery waits for the next batch.

## Recovery

The supervisor records selected IDs locally before processing. It prunes
departed IDs on the next receipt batch. A restart cannot turn an editorial
deferral into repeated model calls. An operator can still retry an arrival
manually. After a stop, failure, interruption or retained checkpoint,
automatic admission waits for explicit recovery. Review the run and its
checkpoint before retrying. No automatic action clears a journal.

The delivery receipt remains the source of truth for the submitted bytes.
The [inbox report](../inbox-runner.md) records the filing outcome. The
attempt list grants no authority and proves neither filing nor receipt
integrity. A crash after recording an attempt can require a manual retry.
