# 12. Claims extraction schema, cue-frame rules, and refusal contract

Date: 2026-12-20

## Status

Proposed (pending maintainer decision for [flyingrobots/reader#343](https://github.com/flyingrobots/reader/issues/343); no extraction runs are enabled)

## Context

Reader has no claims compiler today. Historical exploration recorded in [flyingrobots/reader#32](https://github.com/flyingrobots/reader/issues/32) motivated separating *model-proposed semantic labels* from *code-verified source spans*. Those notes came from a private corpus judged only by LLMs, so they serve strictly as **historical motivation**, not validated acceptance evidence.

Issue #343 asks for a concrete schema and failure contract covering:

1. Claim-term representation (nested JSON vs. line-based outline compiled into the same term model).
2. Cue-frame rules and ambiguity/negation policy.
3. Strict separation between verified source spans and inferred semantic labels.
4. Source hashing, refusal categories, and runner-stamped model provenance.

## Options evaluated

### A. Term representation

| Option | Strengths | Costs | Historical notes (#32) |
| --- | --- | --- | --- |
| **1. Schema-constrained nested JSON terms** | Directly machine-readable; single step from decoder to AST | Harder for small models and humans to repair locally; whole-document constrained decoding can collapse | Per-paragraph temperature-0 calls stayed valid and byte-identical, but with lower coverage |
| **2. Line-based outline compiled into the canonical term model** *(recommended)* | Supports local line-numbered repair errors; keeps nesting flat and readable | Requires a small deterministic parser to produce the canonical term AST | Small-model draft validity improved markedly when paired with line-numbered repair |

### B. Cue ambiguity policy

| Option | Strengths | Costs |
| --- | --- | --- |
| **1. Explicit `alternatives` candidates** *(recommended for genuine tie/ambiguity)* | Preserves competing interpretations without silently discarding meaning or guessing a span | Downstream consumers must handle multi-candidate sites |
| **2. Hard `refusal`** *(required when span cannot be verified or no cue supports a frame)* | Never emits ungrounded claims or invented coordinates | Lower recall on borderline prose |

Neither option may silently guess a source span or invent a frame without a matching cue word.

## Proposed decision (recommended for approval)

1. **Canonical AST with a line-based draft surface.** Models draft a line-based outline; a deterministic parser compiles it into the canonical JSON term model (`atom`, `scope`, `group`, `alternatives`, `negation`, `guard`). Drafts and repair attempts are archived by the harness, never by the model itself.
2. **Closed cue-frame discipline ("no cue, no frame").** Each frame fires only when a word or phrase from its closed list appears inside the verified framing span:
   - `speech` (`said`, `wrote`, `argued`, `claimed`, `stated`)
   - `belief` (`believes`, `thinks`, `assumes`, `suspects`, `holds`)
   - `proposal` (`proposes`, `suggests`, `recommends`, `plans`)
   - `obligation` (`must`, `should`, `requires`, `obligated`, `ought`)
   - `prediction` (`will`, `expects`, `predicts`, `forecasts`, `likely`)
   - `authority` (`according to`, `mandates`, `specifies`, `defines`)
   If no closed-list cue matches, emit an unframed `atom` (or `alternatives` on a tie) — never invent a frame.
3. **Explicit negation handling.** Distinguish syntactic negation (`not`, `never`) from modal/lexical negation (`need not`, `without`, `fails to`). When a lint flags potential negation ambiguity, report it as a structured warning or `alternatives` rather than forcing deletion of the claim.
4. **Strict separation of verified span vs. inferred label.** Every compiled record keeps two disjoint objects:
   - `verified`: populated and checked exclusively by deterministic code (`source_path`, `source_sha256`, `byte_start`, `byte_end`, exact `quote`, `extractor_version`, `anchor_mode`: `exact` | `reanchored` | `snapped`).
   - `inferred`: proposed by the model and labeled as non-deterministic (`term_kind`, `frame`, `cue_text`, `polarity`, `alternatives`).
5. **Runner-stamped provenance.** The harness records model/provider/command/timestamp from its own invocation config. Self-reported model names inside model output are ignored and never persisted as provenance.
6. **Rebuildable, hash-keyed store.** Compiled outputs live under `.reader/claims/` keyed by `(source_sha256, extractor_version)`. Re-runs touch only changed documents. No extraction runs are enabled by this ADR.

## Synthetic examples

### Valid framed `atom` (verified span + inferred label)

Input passage (`library/notes/example.md`, UTF-8 without a trailing newline, with an exclusive byte end):

> The specification requires signed commits before release.

```json
{
  "verified": {
    "source_path": "library/notes/example.md",
    "source_sha256": "6b33c5a7184aa7121d89eae49cae5e2e2e0a81037b069e8969f910536bec9923",
    "byte_start": 0,
    "byte_end": 57,
    "quote": "The specification requires signed commits before release.",
    "extractor_version": "claims-schema/0.1",
    "anchor_mode": "exact"
  },
  "inferred": {
    "term_kind": "atom",
    "frame": "obligation",
    "cue_text": "requires",
    "polarity": "affirmed"
  },
  "provenance": {
    "runner": "reader-claims",
    "provider": "synthetic-fixture",
    "model_id": "configured-by-harness",
    "recorded_at": "2026-12-20T00:00:00Z"
  }
}
```

### Valid `negation` (modal/lexical)

Input: *"Authors need not push tags directly."*

```json
{
  "term_kind": "negation",
  "polarity": "negated",
  "cue_text": "need not",
  "verified_quote": "Authors need not push tags directly."
}
```

### Valid `alternatives` (ambiguous cue tie)

Input: *"The policy specifies operators should rotate keys quarterly."* (`authority` via `"specifies"` vs. `obligation` via `"should"`).

```json
{
  "term_kind": "alternatives",
  "candidates": [
    { "frame": "authority", "cue_text": "specifies" },
    { "frame": "obligation", "cue_text": "should" }
  ],
  "verified_quote": "The policy specifies operators should rotate keys quarterly."
}
```

### Valid `group` and `guard`

Input: *"When the index is stale, rebuild keywords and preserve original bytes."*

```json
{
  "term_kind": "guard",
  "condition_quote": "When the index is stale",
  "body": {
    "term_kind": "group",
    "members": [
      { "quote": "rebuild keywords" },
      { "quote": "preserve original bytes" }
    ]
  }
}
```

## Refusal categories

| Code | Meaning | Synthetic example |
| --- | --- | --- |
| `span_not_found` | Proposed excerpt does not exist verbatim (and fails strict snapping) | Model paraphrases *"requires signed commits"* as *"mandates commit signing"* |
| `span_ambiguous` | Excerpt occurs multiple times without disambiguating context | Quote *"See table."* appears in three sections |
| `cue_missing` | Model assigned a context frame with no closed-list cue inside the span | Frame `prediction` assigned to *"The sky is blue."* |
| `syntax_invalid` | Draft outline fails line-based parser grammar | Missing closing indent or unknown term keyword on line 4 |
| `source_changed` | File bytes changed between snapshot and verification (`source_sha256` mismatch) | Document edited mid-run |
| `self_report_ignored` | Warning (non-fatal) or refusal if provenance disagrees with harness | Output claims `"model": "other-vendor"` while harness invoked a local model |
| `corpus_limit` | Input exceeds configured byte or paragraph limit | Oversized document beyond extraction budget |

_Table 1. Deterministic refusal categories and synthetic triggers._

## Safe intermediate state and reversibility

- **No runtime change:** This ADR adds no parser, runner, or background job.
- **Reversibility:** Fully reversible prior to implementing downstream compiler tasks; because `.reader/claims/` is rebuildable and keyed by `(source_sha256, extractor_version)`, later schema revisions bump `extractor_version` without rewriting source documents.

## Limitations

- No human-annotated gold corpus exists yet; cue lists and ambiguity tie-breaking require empirical validation against public human-labeled fixtures once extraction is implemented.
- Rhetorical questions and nested modal/lexical negation remain hard cases and should default to `alternatives` or `refusal` rather than silent classification.
