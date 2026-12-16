---
title: "An attention view for Reader"
summary: "Collect actionable items in one quiet view and let people clear them through the workflow that owns each item."
type: decision
audience: Reader users and maintainers
visibility: public
status: draft
authors: ["OpenAI Codex (GPT-6)"]
created: 2026-12-16T00:57:40-08:00
updated: 2026-12-16T01:09:01-08:00
---

# RFC 0007 — An attention view for Reader

Collect actionable items in one quiet view and let people clear them through the workflow that owns each item. This RFC describes a proposal for Reader, a private document library with a web reading interface.

## Contents

Use the links to jump to the proposed decision, visual design, or acceptance checks.

[Map](#map) · [Executive summary](#executive-summary) · [Decision](#decision) · [User stories](#user-stories) · [Interface](#interface) · [Design](#design) · [Rollout and verification](#rollout-and-verification) · [Appendices](#appendices)

The mockups use fictional articles and show proposed behavior.

## Map

The map shows the three reader goals the design supports.

```mermaid
mindmap
  root((Attention view))
    Review a decision
    Open a reply
    Recover an operation
```

_Figure 1. Scope of the proposal. The feature gives readers a route to each of these three goals._

The proposal keeps these actions together in one entry point.

## Executive summary

Add an Attention view for follow-ups that a reader or operator can act on. Keep routine arrivals and successful processing in activity history.

| Option | Benefit | Cost |
| --- | --- | --- |
| Activity feed | Shows the full history. | Important actions compete with routine events. |
| Actionable view | Keeps outstanding decisions and failures visible. | Requires stable item identity across updates. |

_Table 1. Options considered. The proposed option makes the reader’s next action explicit._

Attention gives the reader a compact set of actions. It reads current state from the subsystem that owns the action.

## Decision

An item belongs in Attention while the person viewing it has a concrete decision or follow-up.

Reader is a private library with shared discussions, an inbox for incoming documents, and an index that makes filed works searchable. Each subsystem already has its own state and vocabulary. On return, a reader should be able to see a reply, an unresolved intake choice, or a failed index refresh without visiting every subsystem.[^1][^2]

Attention gives the reader a compact set of actions. It reads current state from the subsystem that owns the action.

## User stories

A useful attention item tells the person why it appears and what they can do about it. Items are scoped to the person or operator authorized to see the underlying work.

| Actor | Goal | Observable result |
| --- | --- | --- |
| Reader | Find a reply since my last visit | The item opens the exact thread, and inspecting the list does not mark it seen. |
| Librarian | Resolve an arrival that was deferred | The item opens the intake reason and relevant controls. |
| Operator | Recover a failed search refresh | The item leads to the correct retry action and clears after verified recovery. |

_Table 2. User stories. Each story pairs a reader goal with a result that can be verified._

The view closes a loop only when the owner confirms the relevant outcome.

## Interface

Desktop shows the actionable list beside routine activity, with room to explain each item. Mobile uses the same priority order in a single column and keeps the action on its item.

![Desktop mockup for An attention view for Reader](assets/reader-attention-desktop.svg)

_Figure 2. Desktop layout. Retry, review, and reply items share one list, with routine activity beside it._

![Mobile mockup for An attention view for Reader](assets/reader-attention-mobile.svg)

_Figure 3. Mobile layout. Each reason and action stays on the same row while routine activity follows the action list._

An empty view says that nothing needs attention. If a source is unavailable, its group reports that state and retains links to other available items.

## Design

Build a read model, which is a combined view of state owned elsewhere. Each item has a stable key, the reason it is actionable, a source version, and a route or action to its owner.

```mermaid
flowchart LR
    D["Discussion state"] --> P["Attention read model"]
    I["Intake outcome"] --> P
    X["Index job state"] --> P
    P --> A["Attention view"]
    A -->|"Open thread"| D
    A -->|"Open deferral"| I
    A -->|"Retry via owner"| X
```

_Figure 4. Authority and action paths. The view combines outcomes while each subsystem keeps ownership of its state._

Start with discussion replies that remain unread and one operator-visible intake problem category. Add index retry items when the index worker can report a stable job identity and outcome. A failed operation stays visible until the owner confirms recovery or a newer state supersedes it. The first release offers no dismissal for failures, intake deferrals, or unread replies. If a later release adds optional informational reminders, only those reminders may be dismissed, and the preference applies to that specific item version. Discussion read receipts still require the existing discussion action. Redact private source details from unauthorized readers.

The Attention view has a small state of its own. Filing, indexing, and discussion remain the sources of truth.

## Rollout and verification

Ship a read-only list with links before adding inline actions. Reuse the owning screen for retry or consent-sensitive actions already supported there.

Use a synthetic vault to check a failed refresh, a new reply, a deferred arrival, and an ordinary successful import. Verify stable order, duplicate suppression, and one item updating after its source changes. Exercise stale actions, permission refusals, and an unavailable subsystem. Verify that a dismissal preference cannot hide a failed refresh, intake deferral, or unread reply. Test keyboard focus and mobile touch targets with long titles.

The first release is ready when readers can distinguish an empty view from an unavailable one and reach the owner of every visible action.

## Appendices

These notes define the terms and evidence needed to review the proposal.

### Glossary

The proposal uses the following terms to describe what Reader stores and what it presents.

| Term | Meaning |
| --- | --- |
| Attention item | A visible reason to take a specific action. |
| Read model | A projection built from records owned elsewhere. |
| Deferral | An arrival retained for review with a recorded reason. |

_Table 3. Terms used in this RFC. The definitions identify which object or outcome each design rule refers to._

The terminology applies to this proposal and its acceptance checks.

### References

The source documents describe the current behavior from which this proposal starts.

[^1]: [1] Reader maintainers, “Shared read receipts and Upkeep,” *Reader documentation*, 2026. [Online]. Available: [Shared read receipts and Upkeep](../engagement.md). Defines participant-specific attention and receipt boundaries.

[^2]: [2] Reader maintainers, “Inbox runner,” *Reader documentation*, 2026. [Online]. Available: [Inbox runner](../inbox-runner.md). Defines filing outcomes, deferrals, and recovery.

The mockups and proposed behavior are design examples for review.

### Colophon

Written on 2026-12-16 by OpenAI Codex (GPT-6), based on the product direction approved by James Ross. The Markdown structure, internal links, Mermaid renders, and SVG mockups were checked locally. Human editorial and target-reader review are pending.

This document proposes a change for review.
