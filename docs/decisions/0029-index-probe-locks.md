# ADR 0029 — Bound lock acquisition for index checks

## Context

A full audit or post-build verification occupies Reader’s only maintenance
slot. Waiting indefinitely for another process to release the Browse or
Catalog lock also prevents independent checks and later jobs from running.

## Decision

Each Browse and Catalog check tries the existing exclusive file lock for
up to 500 ms, using a monotonic deadline. Short waits can succeed without
an operator retry. Writers keep their blocking acquisitions. The same
thread owns the descriptor through the operation and closes it on exit.

If the deadline expires, the probe reports `busy`. For both contention
and errors, Reader records the attempt separately from any previous
measurements and their dates. A failed first attempt has no measurement.
The audit continues in order and retains admission until it finishes.

## Consequences

An audit can complete with freshness still unknown for a busy index.
The [Indexes inspector](../topics/indexes.md#checked-versus-built) distinguishes
the attempt from the last measurement. Command-line checks report contention
as an error and can be retried. The deadline covers acquisition only.
Navigation rendering, source hashing and publication keep their existing
resource limits.

The same deadline applies when filing verifies Catalog and configured
Browse after publishing their outputs. Contention can interrupt a batch
after a move and before the filing commit. The journal retains the decision
and payload so the next run can resume verification. The
[recovery tests](../../tests/test_intake.py) exercise both boundaries.

The [lock tests](../../tests/test_index_locks.py) hold each lock across a
full audit and verification, then check recovery and writer exclusion.
