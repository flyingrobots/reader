# ADR 0007 — Report Reader readiness with bounded, read-only probes

Status: Accepted

## Context

A Reader installation can support reading and local filing even when optional voice providers and companions are missing. An operator needs to know whether Reader can use the selected vault and what each missing tool affects.

## Decision

Expose a versioned readiness report with four check states: `ok`, `recommended`, `not_configured`, and `problem`. Required failures make Reader unready. Missing optional components explain the unavailable capabilities and how to configure them. Both the human-readable and JSON views come from this report.

Doctor probes installed tools with bounded output and elapsed time. A probe that cannot finish, including a child that retains its output pipe, reports a problem and stops the owned process group. Doctor performs diagnosis without installing or configuring dependencies.

## Alternatives and consequences

A binary pass or fail would hide the difference between an unusable vault and an optional voice that was never configured. Automatically repairing failures would require filesystem and credential authority beyond diagnosis. The versioned report lets both operators and tools act on specific findings while keeping repair a separate action.

[Doctor reference](../doctor.md)
