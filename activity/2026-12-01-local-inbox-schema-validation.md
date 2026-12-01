# Local inbox schema validation for Reader #363

The sandboxed model chain, local model, local provider, local model log and
inbox runner suites passed 122 tests. Before the change, the reasoning-only
stream regression reported an invalid answer. After the change, it verified
the strict schema on the wire, the distinct token-cap outcome, and the archived
event and character counts. The regression passed ten repeated sandboxed runs.

One synthetic Markdown arrival was classified by the configured reasoning model
over loopback, with the workstation GPU lock held. With one existing collection,
the unmodified editorial validator accepted a `file` decision in 6.19 seconds.
With no existing collections, a separate reply was valid JSON but failed
editorial validation because it selected a reserved collection. Each setup
was tried once. The probe exercised classification and editorial validation
through `intake.model_call`. It stopped before applying or committing a filing.

This evidence covers one real local backend and the fake provider fixtures.
It does not establish latency across arrivals or compatibility with every
OpenAI-compatible endpoint.
