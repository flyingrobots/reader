# RFC 0003 — A librarian reading handoff after intake

Status: Proposed

## Summary

A verified inbox run should give the librarian a bounded way to choose what to read next. Preserve intake completion and the option to stop after filing.

## Context

The intake model sees excerpts to classify arrivals. Reader already tracks curator dispositions, exact editions, discussion, and reading coverage. A run report can link to filed items, but it does not offer a reading handoff that connects this batch with the curator's existing queue.

## Proposal

Add a **Recently filed** handoff to the successful run report and the curation entry point. Populate it only from verified filed outcomes. Show the title, source, edition options, and a reason to open the item when useful. Label any recommendation derived from an excerpt and keep the exact source available. Include dispositions for the current librarian only.

The librarian may choose a single work or bounded passage. An explicit action begins reading and allows normal highlights, comments, and curation dispositions tied to actual coverage. When a reading warrants a response, the librarian may leave an attributed source-anchored note or publish a separately authored reflection through the existing writing workflow. It should distinguish a source claim, a checked fact, and an interpretation. No automatic reading receipt, annotation, or original writing follows a successful import.

## Alternatives and trade-offs

An automatic review of every arrival adds work before the reader gets value and makes it easy to overstate coverage. A generic link to the entire curation backlog preserves choice but hides what just arrived. A batch-scoped handoff makes the choice cheap while leaving discovery across the broader library available.

## Acceptance and rollout

1. Verify the handoff shows a run's filed works, omits deferred items, and does not duplicate a work on retry.
2. Opening the handoff creates no seen state or curation disposition. Opening a work uses the existing edition-aware reading entry point.
3. Record a partial reading and a source-anchored observation in a synthetic vault. Confirm the source remains unchanged and the evidence refers to the inspected edition.
4. Confirm filing finishes normally if no librarian opens the handoff or a reading session stops.

[Curation](../curation.md) · [Bounded reading](../bounded-reading.md) · [Inbox runner](../inbox-runner.md)
