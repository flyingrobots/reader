# ADR 0026 — Parse frontmatter once during keyword indexing

Status: Accepted

## Context

Keyword indexing inspects each Markdown header to record metadata and
diagnostics. Extracting the text requested the same metadata again. For a
versioned document each request also parsed the header a second time to
check [YAML authoring style](0025-catalog-yaml-style.md).

## Decision

Keep Reader's safe YAML loaders and their duplicate-key, alias and timestamp
rules. Compose the bounded header once, construct its values from that node
and use the same node for style checks. The node retains the quoting and
collection styles that the constructed values lose.

During indexing, use the result of the catalog-aware metadata inspection
and request only text from the extractor. Other callers of `extract` still
receive metadata by default.

## Consequences

The node lives only for the current parse. The public decoder still returns
the source header, body bytes and decoded values. Keeping the same parser
preserves the error messages and locations used in catalog diagnostics.
The keyword index regression in `tests/test_metadata.py` counts parses and
checks the diagnostics for invalid style and duplicate keys.
