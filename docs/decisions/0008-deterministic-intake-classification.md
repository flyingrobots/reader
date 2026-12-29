# 8. Deterministic inbox classification and minimal-choice LLM calls

Date: 2026-12-19

## Status

Accepted

## Context

Inbox intake previously asked the configured model to produce a full 10-field JSON editorial decision (`source`, `snapshot_sha256`, `disposition`, `collection`, `slug`, `title`, `author`, `project`, `summary`, `reason`) for every arrival. In practice, most arrivals already carry provenance (`author`, `project`) in `receipt.json` and structured YAML frontmatter (`title`, `summary`, `authors`, `project`) in the primary document. Asking small local models to echo hashes, invent slugs, and populate free-text fields caused two avoidable failure modes:

1. Schema/validation rejections (`"invalid"`) on fields that were already deterministically known.
2. Misused `defer` dispositions on complete, well-formed documents (for example, placing a document summary in `reason` instead of filing).

## Decision

1. **Deterministic extraction first:** Before invoking any model, extract `source`, `snapshot_sha256`, `title`, `slug`, `author`, `project`, and `summary` deterministically from the frozen arrival inventory, `receipt.json` provenance, primary document frontmatter/headings/prose, and configured projects.
2. **Zero-LLM filing when collection is known:** When the arrival has readable text, no unreadable PDF refusal, a non-empty `title` and `summary`, and a `collection` that deterministically matches a non-reserved existing collection (via frontmatter `collection` or slugified `project`), classify and file the arrival without an LLM call.
3. **Minimal-choice LLM fallback:** When an LLM call is still needed (for example, when `collection` is not yet established or a mixed bundle includes an unreadable PDF), keep the model's task minimal: present the pre-extracted fields and ask the model only to select `choice` from an explicit `enum` of available collection options (plus `defer` with a `reason`), then assemble the full validated decision in Python.
4. **Oversized context preservation:** Arrivals exceeding the single-call context budget retain the existing bounded map-reduce classification path.

### Extension on 2026-12-28 for delivered diffs, JSON and Zsh scripts

A delivery can identify a useful file even when its contents offer no prose
summary. A patch or script can also contain private values. For a receipt's
declared primary document ending in `.diff`, `.json` or `.zsh`, accept the
following evidence in place of a prose excerpt.

- Reader checks up to the first 16,000 bytes locally. The sample must decode
  as UTF-8, contain non-whitespace text and have no NUL. A partial character
  at the sample limit can be left out only when more file bytes remain.
  The receipt itself and attachments cannot supply this evidence.
- The cleaned delivery title labels the item. The description gives the
  format indicated by the extension, the inventoried byte count and the
  limits of the check. It attributes the title to the receipt. This does
  not verify syntax, authorship, file contents or the sender's claims.
- The existing rules still require a title, a description and a matching
  non-reserved collection for filing without a model. That path also
  requires a readable excerpt for every inventoried PDF. If another file
  supplies a prose excerpt, a model can still assess a mixed bundle and
  choose a collection or defer. A sample cannot override PDF deferral,
  snapshot checks, decision validation or the oversized context path.

Reader never executes these files or includes their bodies in classification
prompts, even when a model must choose a collection. Delivery metadata and
other supported excerpts remain subject to the [inbox provider and privacy
settings](../inbox-runner.md). This decision grants no new display support.

## Consequences

- Arrivals with complete provenance/frontmatter and an existing project collection are classified deterministically in Python with no model latency or formatting failures.
- When a local model is invoked for an unknown collection, constrained `enum` decoding prevents malformed slugs, mismatched hashes, and missing fields.
- Existing `validate_decision` and `DECISION_FIELDS` invariants remain unchanged.
