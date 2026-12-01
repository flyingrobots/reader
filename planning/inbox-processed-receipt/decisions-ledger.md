# Decisions ledger — Inbox processed receipts

| ADR | Issue | Conclusion | Remarks | Action(s) Required |
| --- | --- | --- | --- | --- |
| [0003](../../docs/decisions/0003-inbox-processed-receipts.md) | Durable receipt identity, evidence links and recovery | OPEN | Maintainer ruling pending. Round 1 records the linked execution receipt proposal. | R1, R2, R3 |

## Required work

- **R1 · Reader maintainer · Open.** Obtain counsel and settle the receipt
  boundary. Closure requires a recorded ruling and dispositions for any findings.
- **R2 · Reader implementation · Open.** Capture each configured provider's
  observable request and response before parsing, with bounded CLI capture,
  explicit truncation or missing telemetry, and a separate attempt for model
  fallback. Verify success, malformed reply, timeout, and rejected output.
- **R3 · Reader implementation · Open.** Make the durable receipt discoverable
  from Admin after later runs. Verify every arrival in a mixed run, a failed run
  followed by a retry, a restart after a batch commit, and a no-model run.
  Follow the receipt from a filed article through the actual model attempts.

R2 and R3 are implementation actions. R3 depends on the ruling.
