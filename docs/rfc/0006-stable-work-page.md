---
title: "A stable page for each library work"
summary: "Give a work a lasting address that keeps its reading entry point, editions, and provenance together."
type: decision
audience: Reader users and maintainers
visibility: public
status: draft
authors: ["OpenAI Codex (GPT-6)"]
created: 2026-12-16T00:57:40-08:00
---

# RFC 0006 — A stable page for each library work

Give a work a lasting address that keeps its reading entry point, editions, and provenance together. This RFC describes a proposal for Reader, a private document library with a web reading interface.

## Contents

Use the links to jump to the proposed decision, visual design, or acceptance checks.

[Map](#map) · [Executive summary](#executive-summary) · [Decision](#decision) · [User stories](#user-stories) · [Interface](#interface) · [Design](#design) · [Rollout and verification](#rollout-and-verification) · [Appendices](#appendices)

The mockups use fictional articles and show proposed behavior.

## Map

The map shows the three reader goals the design supports.

```mermaid
mindmap
  root((Stable work page))
    Continue reading
    Browse editions
    Inspect provenance
```

_Figure 1. Scope of the proposal. The feature gives readers a route to each of these three goals._

The proposal keeps these actions together in one entry point.

## Executive summary

Give each library work one stable page with a primary reading action. Keep citations addressed to exact editions so an ordinary visit can resume a reader’s work while a citation still opens the source it names.

| Option | Benefit | Cost |
| --- | --- | --- |
| Direct file links | Already supported and precise for a particular file. | The entry point can change when the file moves. |
| Stable work page | Offers a durable landing page with a clear reading action. | Requires preserved identity and aliases. |

_Table 1. Options considered. The proposed option makes the reader’s next action explicit._

The stable page identifies the work. Its links identify the precise edition or representation needed for each action.

## Decision

Use a work address for browsing and an edition address for citation. Each route answers a different reader question.

A notebook, report, or article can exist as a delivered source, a formatting-only reading copy, or a revised edition. Reader already surfaces edition families and Git history, and reading positions are tied to source versions.[^1] A person returning to a work needs a durable entry point that remains meaningful if its files move.

The stable page identifies the work. Its links identify the precise edition or representation needed for each action.

## User stories

The page answers three questions in order: where to continue, what versions exist, and where this work came from.

| Actor | Goal | Observable result |
| --- | --- | --- |
| Returning reader | Open a saved work and continue reading | The page identifies the saved edition and opens its verified bookmark. |
| Researcher | Follow a citation from an earlier edition | The citation opens the edition and passage it named or reports why it cannot. |
| Librarian | Inspect an original and its reading copy | Both files appear with their source relationship and preserve their own coordinates. |

_Table 2. User stories. Each story pairs a reader goal with a result that can be verified._

The work page makes the next step clear while leaving the underlying records inspectable.

## Interface

On desktop, reading actions sit beside provenance while the edition list stays visible below the title. On mobile, the reading action comes first and the same details follow in a single column.

![Desktop mockup for A stable page for each library work](assets/stable-work-page-desktop.svg)

_Figure 2. Desktop layout. Continue reading sits beside the source and filing dates, with alternate editions below._

![Mobile mockup for A stable page for each library work](assets/stable-work-page-mobile.svg)

_Figure 3. Mobile layout. The saved edition and resume control come before the edition list and provenance._

Both layouts expose the same actions. Browser Back restores the earlier position and focus, and opening the work page itself leaves reading coverage untouched.

## Design

A work is a stable grouping, an edition is a particular version of its contents, and a representation is a file used to read that edition. The grouping must preserve ambiguity when available evidence supports several possible relationships.

```mermaid
erDiagram
    WORK ||--|{ EDITION : groups
    EDITION ||--|{ REPRESENTATION : has
    EDITION ||--o{ READING_POSITION : anchors
    REPRESENTATION ||--o{ CITATION : names
    WORK ||--o{ ROUTE_ALIAS : retains
    WORK {
        string work_id PK
        string title
    }
    EDITION {
        string edition_id PK
        string work_id FK
    }
    REPRESENTATION {
        string representation_id PK
        string edition_id FK
        string source_sha256
    }
    READING_POSITION {
        string participant_id
        string edition_id FK
        string source_sha256
    }
    CITATION {
        string representation_id FK
        string source_sha256
        string coordinates
    }
```

_Figure 4. Conceptual identity model. A work address survives a move while a citation remains bound to a representation._

Reuse the existing catalog identity and edition-family evidence where those records supply a stable mapping. Persist an alias when a known work moves. Keep existing direct reader links operational. A collision or unclear family remains a separate work until a supported relation is recorded. A citation resolves its edition and source hash directly, and shows an unavailable state if those bytes cannot be verified.[^2]

The work route should remain stable through ordinary moves. Edition links should retain their original meaning through revisions.

## Rollout and verification

Start with Markdown works that already have durable identities and documented edition relationships. Broaden coverage after proving that moves and retries preserve identity.

Verify that a moved work retains its address, a formatting-only copy remains associated with its source, and a new revision stays in the same work. Verify that two similar titles without a supported relationship remain separate. Test scroll and keyboard paths at desktop and mobile widths, including a missing edition and an unavailable saved position.

The first release is ready when a user can choose between resuming, opening the original, and inspecting another edition without losing the identity of the work.

## Appendices

These notes define the terms and evidence needed to review the proposal.

### Glossary

The proposal uses the following terms to describe what Reader stores and what it presents.

| Term | Meaning |
| --- | --- |
| Work | The grouping a reader recognizes as one article, book, or other item. |
| Edition | A version whose contents can be identified independently. |
| Representation | A file such as an original or its formatting-only reading copy. |

_Table 3. Terms used in this RFC. The definitions identify which object or outcome each design rule refers to._

The terminology applies to this proposal and its acceptance checks.

### References

The source documents describe the current behavior from which this proposal starts.

[^1]: [1] Reader maintainers, “Reader Web,” *Reader documentation*, 2026. [Online]. Available: [Reader Web](../web.md). Describes existing version navigation and reading position.

[^2]: [2] Reader maintainers, “Annotations,” *Reader documentation*, 2026. [Online]. Available: [Annotations](../annotations.md). Describes how Reader anchors a discussion to source evidence.

The mockups and proposed behavior are design examples for review.

### Colophon

Written on 2026-12-16 by OpenAI Codex (GPT-6), based on the product direction approved by James Ross. The Markdown structure, internal links, Mermaid renders, and SVG mockups were checked locally. Human editorial and target-reader review are pending.

This document proposes a change for review.
