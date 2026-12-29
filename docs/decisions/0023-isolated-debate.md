# 23. Run each debate turn in a fresh WASI instance

Accepted 2026-12-29

## Context

Two participants answering the same question should see exactly the same evidence. A shared conversation history, working directory or long-lived process would give a later speaker another way to see a draft. Reader needs to emit the transcript even on a machine with no vault, database or daemon.

## Decision

Use a trusted Wasmtime CLI on the operator's PATH (tested with 51.0.0 on macOS). Supply two to eight local WASI modules in seat order. For example, given two modules implementing the protocol below, run this on a POSIX host.

```sh
reader debate run --topic 'Which garden should we plant?' --rounds 3 --timeout 10 \
  --participant ./orchard.wasm --participant ./meadow.wasm > transcript.json
```

The topic must contain non-whitespace and fit in 4,096 UTF-8 bytes. Choose one to eight rounds and one to sixty seconds per participant per round. Usage errors, including missing Wasmtime, exit 2 before any turn. There is no native executable fallback.

Reader runs seats sequentially. Each receives a single JSON object on stdin followed by EOF. Seats and rounds start at 1. The first round has an empty `previous` array.

```json
{"version":1,"topic":"garden","round":2,"participant":2,"previous":[{"participant":1,"text":"Fruit trees"},{"participant":2,"text":"Wildflowers"}]}
```

Write a nonblank UTF-8 response of at most 8,192 bytes to stdout and exit zero. Reader preserves whitespace and discards stderr. Only after all seats succeed does the array become sealed and eligible for the next prompt. Prior answers are opaque text. A speaker can quote older material in a new answer.

Reader writes one JSON object to stdout. A complete example for a single round follows.

```json
{"version":1,"topic":"garden","status":"complete","rounds":[[{"participant":1,"text":"Fruit trees"},{"participant":2,"text":"Wildflowers"}]]}
```

Exit 0 indicates completion. A failed turn stops the run, discards the open round and returns `status: partial` with only sealed rounds and a `failure` object containing `round`, `participant` and `reason`. Check the runtime and module for `runtime`, `pipe` or `exit`, the reply for `output`, and the budget for `timeout`. These exit 1. During execution SIGINT or SIGTERM yields `cancelled` and exits 130. Start a fresh run to retry.

## Consequences

Each turn has a fresh runtime with empty environment, private pipes, no preopened directories or tools, and network access disabled. Modules must be standalone `.wat` or `.wasm` files. The runtime limits guest execution to one billion fuel units and one linear memory of at most 64 MiB. Reader terminates the owned process group on timeout or cancellation. The transcript contains at most 64 replies.

Use trusted, reasonably sized local module files. Guest limits do not bound host compilation memory or eliminate timing channels. This protocol offers no external model adapters, cryptographic seal, Git recording or offline verification.

Run `python3 scripts/test_jail.py -- .venv/bin/python -m pytest -q tests/test_debate_run.py` to verify the protocol with synthetic participants. The directory isolation probe also requires Wasmtime.
