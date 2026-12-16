---
title: "Resume reading when an edition changes"
summary: "Let a reader continue a saved edition or deliberately switch after seeing what changed around their place."
type: decision
audience: Reader users and maintainers
visibility: public
status: draft
authors: ["OpenAI Codex (GPT-6)"]
created: 2026-12-16T00:57:40-08:00
updated: 2026-12-16T01:09:01-08:00
---

# RFC 0008 — Resume reading when an edition changes

Let a reader continue a saved edition or deliberately switch after seeing what changed around their place. This RFC describes a proposal for Reader, a private document library with a web reading interface.

## Contents

Use the links to jump to the proposed decision, visual design, or acceptance checks.

[Map](#map) · [Executive summary](#executive-summary) · [Decision](#decision) · [User stories](#user-stories) · [Interface](#interface) · [Design](#design) · [Rollout and verification](#rollout-and-verification) · [Appendices](#appendices)

The mockups use fictional articles and show proposed behavior.

## Map

The map shows the three reader goals the design supports.

```mermaid
mindmap
  root((Resume reading))
    Continue saved edition
    Review nearby changes
    Choose newer edition
```

_Figure 1. Scope of the proposal. The feature gives readers a route to each of these three goals._

The proposal keeps these actions together in one entry point.

## Executive summary

When Reader has a saved place and a different edition is available, offer **Continue saved edition** and **Read newer edition**. Show a small comparison near the saved place before the reader chooses.

| Option | Benefit | Cost |
| --- | --- | --- |
| Open newest immediately | Gets to the current text in one step. | The saved position may no longer mean the same thing. |
| Ask when the edition changes | Preserves an explicit choice. | Adds an interaction when a revision appears. |

_Table 1. Options considered. The proposed option makes the reader’s next action explicit._

A resume action should preserve the reader’s place or explain which evidence is missing.

## Decision

Resuming is an edition choice when the saved and available text differ. The choice depends on what Reader can verify about the saved position.

Reader already stores reading positions against source versions and can show historical text and changes.[^1] A bookmark points into particular bytes. After revision, the same offset can land on a different sentence. The resume view should make that situation visible and let the reader decide which edition to open.

A resume action should preserve the reader’s place or explain which evidence is missing.

## User stories

The reader should be able to return to a long article without starting again or silently jumping into revised text.

| Actor | Goal | Observable result |
| --- | --- | --- |
| Returning reader | Keep reading the edition I left | The saved edition opens at its verified place. |
| Reader reviewing a revision | See what changed around my place | The preview separates old and new text and labels a verified match. |
| Reader with a missing edition | Choose where to start in the available edition | The unavailable state gives a section picker or beginning, with no guessed jump. |

_Table 2. User stories. Each story pairs a reader goal with a result that can be verified._

Every path makes the edition choice and landing position visible.

## Interface

On desktop, a compact panel shows the saved edition, the newer edition, and the change around the saved place. On mobile, the comparison follows the two choices in the same narrow column.

![Desktop mockup for Resume reading when an edition changes](assets/edition-resume-desktop.svg)

_Figure 2. Desktop layout. The two edition actions and a nearby text comparison appear together._

![Mobile mockup for Resume reading when an edition changes](assets/edition-resume-mobile.svg)

_Figure 3. Mobile layout. The two choices stack above the matched section and text comparison._

Open the panel at the primary heading and return focus to Resume when dismissed. Touch and keyboard readers can reach both choices without opening the full comparison.

## Design

Resolve the saved edition first and compare only a small neighborhood around the bookmark. A unique, verified match can support a corresponding landing point in the new edition.

```mermaid
sequenceDiagram
    actor R as Reader
    participant W as Reader Web
    participant B as Bookmark store
    participant E as Edition resolver
    R->>W: Resume work
    W->>B: Get saved edition and position
    W->>E: Resolve saved bytes and newer edition
    alt Same edition
        W-->>R: Open verified saved position
    else Newer edition available
        E-->>W: Return comparison and match result
        W-->>R: Show edition choices and landing evidence
        R->>W: Choose edition
        W-->>R: Open chosen edition at confirmed location
    else Saved edition unavailable
        W-->>R: Explain missing edition and show alternatives
    end
```

_Figure 4. Resume sequence. Reader asks for an edition choice only when it has a different edition or cannot recover the saved one._

Reuse the existing reading position and comparison machinery where it supplies exact source bytes.[^2] Keep the original bookmark on a preview or cancellation. Some saved bookmarks have only a progress fraction. Without a source offset or another verified location, show “No exact saved passage” and omit the nearby comparison. Offer approximate resume at the saved fraction only when Reader can open the exact saved bytes. For the newer edition, offer the beginning or a user-chosen section. If the new edition has no verified equivalent, show that and offer a user-chosen section or the beginning. If the saved bytes are absent, state that the old edition is unavailable and do not substitute the newer text under the old label. For the first release, cover Markdown section and text anchors. PDF relocation remains outside that release.

A matched location is evidence about a passage. It does not turn a saved bookmark into a claim that the reader inspected the revised text.

## Rollout and verification

Use the new choice only when resuming a work with a changed or newer edition. Ordinary opens and explicit edition links continue to use their stated destination.

Test unchanged text, inserted material before the bookmark, duplicated nearby text, a deleted section, an absent source offset, inaccessible saved bytes, and cancelling the choice. With a progress-only bookmark, verify that the comparison stays hidden and only the exact saved edition offers an approximate resume. Verify that switching does not overwrite the earlier position before the existing bookmark policy records progress in the chosen edition. Exercise the comparison and both actions in the mobile and desktop layouts.

The first release is ready when every uncertain landing is visible and choosing one edition preserves the ability to return to the other.

## Appendices

These notes define the terms and evidence needed to review the proposal.

### Glossary

The proposal uses the following terms to describe what Reader stores and what it presents.

| Term | Meaning |
| --- | --- |
| Bookmark | The stored reading location tied to an edition and source version. |
| Verified match | A unique location that Reader can confirm against the new source. |
| Comparison neighborhood | The limited text around a saved position used for the preview. |

_Table 3. Terms used in this RFC. The definitions identify which object or outcome each design rule refers to._

The terminology applies to this proposal and its acceptance checks.

### References

The source documents describe the current behavior from which this proposal starts.

[^1]: [1] Reader maintainers, “Reader Web,” *Reader documentation*, 2026. [Online]. Available: [Reader Web](../web.md). Documents edition history, comparisons, and bookmarks.

[^2]: [2] Reader maintainers, “What changed design,” *Reader documentation*, 2026. [Online]. Available: [What changed design](../ui-design/changes.md). Describes the existing comparison interface and its evidence states.

The mockups and proposed behavior are design examples for review.

### Colophon

Written on 2026-12-16 by OpenAI Codex (GPT-6), based on the product direction approved by James Ross. The Markdown structure, internal links, Mermaid renders, and SVG mockups were checked locally. Human editorial and target-reader review are pending.

This document proposes a change for review.
