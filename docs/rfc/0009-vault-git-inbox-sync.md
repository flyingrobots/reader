---
title: "Sync Git-delivered vault inbox entries"
summary: "Explicitly sync a trusted vault Git repository with fast-forward pulls so contributions pushed to inbox/ are discovered, swept, and processed safely."
type: decision
audience: Reader users and maintainers
visibility: public
status: accepted
authors: ["Antigravity on behalf of James"]
created: 2026-12-20T15:17:00-08:00
updated: 2026-12-20T15:52:00-08:00
---

# RFC 0009 — Sync Git-delivered vault inbox entries

Contributions can arrive in a Reader vault via Git commits pushed to the vault repository's `inbox/` directory. Today Reader never fetches or pulls the vault repository: `scripts/reader_service.py` fetches only the Reader *code* repository, and `inbox_paths.sweep(root)` only moves local files already sitting in `inbox/` into `inbox_dir(root)` (`.reader/inbox/` by default, overridable via `READER_INBOX`). This RFC proposes an explicit, trust-gated vault Git sync lifecycle so Git-delivered `inbox/` arrivals are discovered, swept, and processed without risking dirty trees, dangling tracked deletions, lock contention, or untrusted Git execution.

**Status:** Accepted (frozen for implementation). Companion decision record: [ADR 0010](../decisions/0010-vault-git-inbox-sync.md).

## Contents

[Map](#map) · [Executive summary](#executive-summary) · [Problem statement](#problem-statement) · [Decision](#decision) · [Invariants and safety contract](#invariants-and-safety-contract) · [Design](#design) · [Alternatives considered](#alternatives-considered) · [Rollout and verification](#rollout-and-verification) · [Open questions for review](#open-questions-for-review)

## Map

```mermaid
flowchart LR
  R["Vault remote (inbox/ commits)"] --> G["Trust check (explicit opt-in)"]
  G --> L["Acquire vault locks"]
  L --> F["git fetch + git pull --ff-only"]
  F --> S["Discover new inbox/ entries"]
  S --> I["Sweep + intake batch (hooks on)"]
  I --> C["Commit filed batch (+ removals)"]
```

_Figure 1. End-to-end flow for syncing Git-delivered `inbox/` entries._

## Executive summary

Add a single reusable `vault_sync` operation (callable from CLI, web Inbox API, and an optional background server loop) that:

1. Refuses to execute any Git command unless the vault repository is explicitly trusted (matching [ADR 0009](../decisions/0009-reader-init-lifecycle.md)).
2. Acquires the same mutual-exclusion locks as `inbox_runner` and `voice_runner` before touching the vault.
3. Fetches and applies remote commits using `--ff-only` only, surfacing a clear non-destructive status if the vault is dirty, detached, missing an upstream, or diverged.
4. Detects newly arrived entries under `inbox/` (excluding `README.md`, `.DS_Store`, `.delivery-*`, and symlinks) and triggers the existing sweep and intake path.
5. Leaves Git-tracked `inbox/` removals uncommitted only inside an active intake transaction; failed or skipped intake leaves the working tree clean or rolls back cleanly.

| Option | Discovers Git-pushed `inbox/` | Respects ADR 0009 trust | Safe on dirty/diverged vault |
| --- | --- | --- | --- |
| Current behavior (local `sweep()` only) | No | Yes (no Git) | Yes |
| Blind background `git pull` | Yes | No | No |
| **Proposed: trust-gated `--ff-only` sync + intake trigger** | **Yes** | **Yes** | **Yes** |

_Table 1. Comparison of approaches._

## Problem statement

Four gaps prevent Reader from processing Git-delivered contributions automatically and safely:

1. **No vault Git sync.** Neither `reader inbox`, the web server (`src/reader_mcp/web.py`), nor `scripts/reader_service.py` runs `git fetch` or `git pull` on the vault repository. Commits pushed from another machine or collaborator never appear in the live vault until someone pulls manually.
2. **Tracked `inbox/` deletion hazard on *deferred* arrivals.** `src/reader_mcp/inbox_paths.py:sweep(root)` moves files from `inbox/` into `inbox_dir(root)` (`.reader/inbox/` by default) using `os.rename()` the next time arrivals are read. In `src/reader_mcp/intake.py`, `checked_path()` only resolves paths inside `inbox_dir(root)`, so `intake.py` cannot read an arrival until it has been swept. When an arrival is **filed** (`disposition == 'file'`), `apply_plan()` already handles Git-tracked deletions properly by querying `git ls-files -z -- <entry['source']>` and staging the deletion in the filing commit. However, when a Git-tracked arrival is **deferred** (on hold, catalog refusal, unreadable PDF, or no LLM available as in Q6), `apply_plan()` skips it: the run finishes `verified`, the file stays in `inbox_dir(root)`, and `inbox/<arrival>` remains a **dangling tracked deletion** in Git, causing the next `vault_sync` to fail closed with `blocked_dirty`.
3. **Lock and environment gaps across existing modules.**
   - `intake.py:locked_apply()` coordinates vault mutations using the `git-locks` companion (claiming `.git/`, `inbox/`, `library/`, `catalog/`, `indexes/`, `README.md`, `activity/intake/`, `link-repairs/`, and `writings/`). Vault Git sync mutates `.git/` and potentially `inbox/` or `library/`, so omitting `git-locks` leaves a race window.
   - `init.py:init_vault()` treats `trust_repo` as a one-shot flag for that single invocation and persists only the default vault path via `record_default(target)`. Without persisted user-local trust, a user who just ran `reader init` or `reader init --adopt --trust-repo` would hit `skipped_untrusted` on their first `reader inbox --sync`.
   - `intake.py:run_git()` does not yet strip the inherited Git location override variables that `init.py:_git_env()` strips.
4. **Local-commit divergence from `commit_pending_work`.** `intake.py:commit_pending_work()` auto-commits uncommitted work under `SWEPT` (`library/`, `writings/`, `catalog/`, `indexes/`, `README.md`, `link-repairs/`) before filing. Even without new arrivals, a vault running `intake.py` will accumulate local commits that diverge from the remote unless pushed — reinforcing why `vault_sync` must fail closed with `blocked_diverged` rather than auto-merging or rebasing.

## Decision

Adopt the lifecycle recorded in [ADR 0010](../decisions/0010-vault-git-inbox-sync.md):

1. **Explicit, persisted repository trust.** Vault Git sync never invokes a `git` subprocess unless the vault has explicit Git trust (CLI `--trust-repo` or an explicit user-local trust record stored outside the vault alongside `vault_config.py` — never in a file inside the vault repo). Fresh `reader init` vaults (created by Reader itself) and `reader init --adopt --trust-repo` should record user-local trust when opted in so the first `reader inbox --sync` succeeds without repeating `--trust-repo`.
2. **Fast-forward only.** Sync runs `git fetch` and `git merge --ff-only @{upstream}` (equivalent to `git pull --ff-only`), with no merge commits, rebases, stashes, resets, or hook bypasses.
3. **Shared environment isolation.** Extract a shared `_git_env()` helper (reused by `init.py`, `vault_sync.py`, and `intake.py:run_git()`) that strips inherited Git location overrides (`GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_OBJECT_DIRECTORY`, `GIT_ALTERNATE_OBJECT_DIRECTORIES`, `GIT_COMMON_DIR`) and sets `GIT_TERMINAL_PROMPT=0`.
4. **Full lock coordination (including `git-locks`).** Acquire the inbox runner lock (`.reader/inbox-runner/run.lock`), confirm no voice chat turn is running (`.reader/voice-runner/run.lock`), respect Upkeep intake claims, **and** claim `.git/` and the working-tree paths via `git-locks` when `find_git_locks(root=root)` is available — releasing the `git-locks` claim **before** handing off to `intake.py` so `locked_apply()` does not contend with it.
5. **Tracked `inbox/` handling (including deferred arrivals).**
   - Always resolve the physical inbox directory through `inbox_paths.inbox_dir(root)` so `READER_INBOX` overrides (including `READER_INBOX=inbox`, where `sweep()` is already a no-op) work without hardcoding `.reader/inbox/`.
   - Read-only listing views (`GET /api/inbox` / `inventory(..., strict=True)`) must not silently delete Git-tracked `inbox/` files before an intake run is authorized.
   - When an authorized intake run defers or skips a Git-tracked arrival (on hold, catalog refusal, unreadable PDF, or no LLM available), **restore the deferred file from `inbox_dir(root)` back to `inbox/`** (or avoid sweeping tracked files until `apply_plan()` files them, teaching `checked_path()` to fall back to `root / logical`). The default recommendation is restoring deferred Git-tracked arrivals back to `inbox/` after `intake.py` finishes so `checked_path()` stays strictly scoped to `inbox_dir(root)` and no dangling tracked deletion remains to deadlock the next `vault_sync` with `blocked_dirty`.
   - Do **not** ignore tracked `inbox/` deletions matching files in `inbox_dir(root)` when checking `blocked_dirty`, because `git merge --ff-only` can still fail if a remote commit modifies the same `inbox/` path.
6. **Three entry points, one primitive.**
   - **CLI:** `reader inbox --sync` (explicit one-shot sync, optional `--trust-repo` when not already opted in).
   - **Web / API:** An explicit sync action on the Inbox page (e.g., `POST /api/inbox/sync` returning structured status: `up_to_date`, `updated`, `skipped_untrusted`, `skipped_no_remote`, `blocked_detached`, `blocked_dirty`, `blocked_diverged`, `busy`, `error`).
   - **Optional server loop:** Periodic sync on a configurable interval (off by default; enabled explicitly per deployment, e.g., on `mac-desk`).

## Invariants and safety contract

- **Zero Git commands on untrusted vaults.** When trust is absent, return `skipped_untrusted` immediately after filesystem checks only.
- **Zero destructive Git operations.** Never run `reset --hard`, `clean -f`, `stash`, `rebase`, `checkout --`, force-push, or `--no-verify`.
- **No silent overwrites.** `sweep()` keeps its existing non-overwriting contract; name collisions between `inbox/` and `.reader/inbox/` are reported as conflicts and left untouched.
- **Bounded execution.** Every Git subprocess runs with explicit argv (no shell), a finite timeout, and `stdin=DEVNULL` / `GIT_TERMINAL_PROMPT=0` so background sync can never hang on an interactive credential prompt.
- **Hooks run normally.** Any commit produced by intake after syncing executes all configured Git hooks; a rejecting hook stops the batch and leaves arrivals recoverable.
- **Auditability.** Each sync records a structured outcome (previous HEAD, new HEAD, count of new `inbox/` paths, refusal/skip reason, timestamp) in `.reader/inbox-runner/` without leaking secrets or tokens.

## Design

### Sync states

| Status | Meaning | Next step |
| --- | --- | --- |
| `up_to_date` | Upstream fetched; HEAD unchanged; check existing `inbox/` only | Run intake only if waiting arrivals exist |
| `updated` | Fast-forwarded HEAD; new commits fetched | Scan `inbox/` and queue/run intake if entries exist |
| `skipped_untrusted` | Vault has `.git` metadata but no explicit trust opt-in | Inform user; run zero Git commands |
| `skipped_no_remote` | Local-only vault (no remote / no upstream tracking branch) | Skip pull; continue with local inbox |
| `blocked_detached` | Vault HEAD is detached (no branch/upstream to fast-forward) | Leave tree untouched; surface status in CLI/UI |
| `blocked_dirty` | Uncommitted tracked changes prevent safe fast-forward | Leave tree untouched; surface status in CLI/UI |
| `blocked_diverged` | Local HEAD and upstream have diverged | Leave tree untouched; require manual resolution |
| `busy` | Active inbox run, voice turn, or Upkeep claim holds the vault | Defer until next explicit or scheduled run |
| `error` | Network, auth, timeout, or Git failure | Log bounded diagnostic; retry later |

_Table 2. Structured outcomes returned by the shared `vault_sync` operation._

### Interaction with `sweep()`, `checked_path()`, and `intake.py`

1. Before calling `git fetch`, check trust, runner locks, Upkeep claims, and acquire the `git-locks` claim on `.git/` plus affected working-tree paths (when `find_git_locks(root=root)` is available).
2. Record `old_head = rev-parse HEAD` and verify no conflicting local changes block a fast-forward pull.
3. Run `git fetch` (bounded timeout, shared `_git_env()` with `GIT_TERMINAL_PROMPT=0`).
4. If `HEAD` is behind upstream, run `git merge --ff-only <upstream>` (never auto-merge). Note that vaults running `intake.py:commit_pending_work()` will accumulate local commits under `SWEPT` (`library/`, `writings/`, `catalog/`, `indexes/`, `README.md`, `link-repairs/`); if unpushed local commits diverge from upstream, fail closed with `blocked_diverged`.
5. Record `new_head = rev-parse HEAD` and compute `git diff --name-only --diff-filter=AMR -z <old_head>..<new_head> -- inbox/` (so remote deletions in `inbox/` are excluded and non-ASCII filenames are not octal-escaped), plus inspect any pre-existing regular files in `inbox/` outside `KEEP`.
6. Release the `git-locks` claim **before** handing off to `intake.py` so `locked_apply()` acquires its own claim cleanly without self-contention.
7. When intake is triggered, sweep waiting arrivals into `inbox_dir(root)` (a no-op when `READER_INBOX=inbox`) and run `intake.py` under its existing lock and hook guarantees.
8. For arrivals that `apply_plan()` **files**, the existing `git ls-files -z -- <entry['source']>` logic in `apply_plan()` stages and commits the tracked `inbox/` deletion.
9. For Git-tracked arrivals that `apply_plan()` **defers** (on hold, catalog refusal, unreadable PDF, or no LLM available) — or if intake fails/interrupts — move those files back from `inbox_dir(root)` to `inbox/` so the working tree never retains dangling tracked deletions that would deadlock the next `vault_sync` with `blocked_dirty`.

### Optional periodic sync (deployment opt-in)

When explicitly enabled via configuration (for example, `READER_VAULT_SYNC_INTERVAL_SECONDS` with a minimum floor such as 60 seconds, defaulting to `0` / disabled):

- A single daemon thread (or launchd task) invokes the same `vault_sync` primitive.
- Overlapping runs are prevented by the lock check (`busy` returns cleanly without queuing a backlog).
- Repeated transient errors use bounded backoff and never spam logs.

## Alternatives considered

1. **Always pull on server startup and every timer tick without opt-in.** Rejected: violates ADR 0009's trust boundary by running Git against adopted repositories without consent, and surprises users who manage vault Git manually.
2. **Keep `inbox/` untracked or force contributors to use SSH/HTTP delivery only.** Rejected: Git-based contribution to `inbox/` is already a real workflow across machines and collaborators; Reader should accommodate it cleanly rather than forcing every sender onto a delivery key.
3. **Auto-stash / auto-rebase on dirty or diverged vaults.** Rejected: risks corrupting uncommitted edits, silently creating merge conflicts, or rewriting history on a user's personal knowledge vault.
4. **Watch `inbox/` via OS filesystem events (`FSEvents`/`inotify`) only.** Rejected: filesystem events only catch local writes, not remote Git commits that have never been fetched.

## Rollout and verification

1. **Phase 1 — Sync primitive + tests (synthetic bare remote).**
   - Add `src/reader_mcp/vault_sync.py` with full unit/integration coverage against a synthetic local bare Git remote:
     - `up_to_date`, `updated` (new commit in `inbox/`), `skipped_untrusted` (verifying zero Git subprocess calls), `skipped_no_remote`, `blocked_dirty`, `blocked_diverged`, `busy`, and timeout/`GIT_TERMINAL_PROMPT=0`.
     - Inherited `GIT_DIR`/`GIT_WORK_TREE` stripping test (using the shared `_git_env()` helper across `init.py`, `vault_sync.py`, and `intake.py`).
     - `git-locks` claim acquired before `fetch`/`merge --ff-only` and released before handing off to `intake.py:locked_apply()`.
     - `READER_INBOX=inbox` override verified as a no-op sweep without hardcoding `.reader/inbox/`.
     - Git-tracked `inbox/` file filed and committed by `apply_plan()`, **plus** deferred Git-tracked `inbox/` arrival (and failed/interrupted intake) restored to `inbox/` so the next `vault_sync` returns `up_to_date` instead of deadlocking on `blocked_dirty`.
     - Diverged vault regression test simulating a local `commit_pending_work()` commit against a new remote commit (`blocked_diverged`).
2. **Phase 2 — CLI & API wiring.**
   - Wire `reader inbox --sync` and `POST /api/inbox/sync` (plus UI status readout on the Inbox page).
3. **Phase 3 — Optional periodic sync & `mac-desk` opt-in.**
   - Add opt-in interval setting (default disabled), document deployment setup in `docs/separate-vault.md` / `docs/inbox-runner.md`, and enable on `mac-desk` only after verification.

## Open questions for review

| # | Question | Default proposal in this draft |
| --- | --- | --- |
| Q1 | Where should persistent vault Git trust live, and should `reader init` / `reader init --adopt --trust-repo` record it automatically? | Outside the vault itself, in user-local config (alongside `vault_config.py`), never inside the vault repo. Recommend recording trust automatically for fresh `reader init` vaults and `reader init --adopt --trust-repo` so the first `reader inbox --sync` does not hit `skipped_untrusted`. |
| Q2 | Should `vault_sync` pull on **every** `reader inbox` run when trusted, or only when `--sync` / auto-sync is enabled? | Opt-in (`--sync` flag or explicit server config); keep plain `reader inbox` local-only unless configured otherwise. |
| Q3 | Should `sweep()` stop touching Git-tracked `inbox/` files during read-only `GET /api/inbox`? | Yes: read-only views should list tracked `inbox/` entries in place, and only move them during an authorized intake run. |
| Q4 | When a remote commit adds files outside `inbox/` (e.g. direct `library/` edits), should `vault_sync` also trigger an incremental search index rebuild? | Yes, follow-up or optional post-pull step (`search_guard.run_index(..., semantic=False)`) when `library/` changed; out of scope for Phase 1 unless desired. |
| Q5 | Should periodic sync run inside the Reader web server process, or as a separate scheduled job / launchd agent (like `reader_service.py`)? | Shared `vault_sync` primitive callable by both; decide which host loop owns scheduling on `mac-desk`. |
| Q6 | What should happen if a vault remote commit adds a file in `inbox/` and **no LLM** is available (only deterministic intake can run)? | Run deterministic intake ([ADR 0008](../decisions/0008-deterministic-intake-classification.md)); restore any deferred Git-tracked arrivals to `inbox/` so they remain visibly waiting without blocking future pulls. |
| Q7 | On deferred Git-tracked arrivals, do we prefer restoring them back to `inbox/` after `intake.py` finishes, or teaching `intake.py:checked_path()` to fall back to `root / logical` so tracked files are swept only when filed? | Restore deferred Git-tracked arrivals back to `inbox/` after `intake.py` finishes (keeps `checked_path()` strictly scoped to `inbox_dir(root)` and avoids partial-move edge cases). |
| Q8 | Should `vault_sync` ever push local commits (including `commit_pending_work()` and filing commits) back to the remote, or stay strictly pull-only? | Stay pull-only in Phase 1; note explicitly that local `commit_pending_work()` / filing commits will eventually require pushing (or manual sync) to avoid `blocked_diverged`. |
