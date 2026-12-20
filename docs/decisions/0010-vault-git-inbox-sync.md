# 10. Trust-gated Git sync for vault `inbox/` contributions

Date: 2026-12-20

## Status

Accepted (companion to [RFC 0009](../rfc/0009-vault-git-inbox-sync.md))

## Context

Contributors and other machines can push new arrivals directly to a vault Git repository's `inbox/` directory. Reader currently has no vault Git sync mechanism (`scripts/reader_service.py` fetches only the Reader *code* repository), and `inbox_paths.sweep(root)` moves local files out of `inbox/` into `inbox_dir(root)` (`.reader/inbox/` by default, overridable via `READER_INBOX`) whenever arrivals are read. While `intake.py:apply_plan()` already stages and commits tracked `inbox/` deletions when an arrival is **filed** (`disposition == 'file'`), `checked_path()` only resolves inside `inbox_dir(root)` and **deferred** tracked arrivals remain in `inbox_dir(root)` as dangling tracked deletions in Git — which would cause subsequent `--ff-only` pulls to fail closed with `blocked_dirty`. Meanwhile, `intake.py:locked_apply()` coordinates vault writes with `git-locks`, `intake.py:commit_pending_work()` creates local commits under `SWEPT` that can diverge from a remote unless pushed, `intake.py:run_git()` does not yet strip inherited Git override variables, and [ADR 0009](0009-reader-init-lifecycle.md) requires explicit repository trust (currently one-shot in `init.py`) before Reader invokes Git commands against an adopted repository.

## Decision

1. **Trust before Git, persisted outside the vault.** Any vault Git sync operation requires explicit repository trust (via `--trust-repo` or an explicit user-local trust record stored outside the vault alongside `vault_config.py`). When trust is absent, sync invokes zero Git commands and returns `skipped_untrusted`. Trust is never inferred from `.git` metadata or Git configuration. Fresh `reader init` vaults and `reader init --adopt --trust-repo` record user-local trust automatically so the first `reader inbox --sync` does not hit `skipped_untrusted`.
2. **Fast-forward only, non-destructive, shared `_git_env()`.** Sync runs `git fetch` and `git merge --ff-only <upstream>` with bounded timeouts, explicit argv (no shell), and a shared `_git_env()` helper (reused by `init.py`, `vault_sync.py`, and `intake.py:run_git()`) that strips inherited Git location override variables (`GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_OBJECT_DIRECTORY`, `GIT_ALTERNATE_OBJECT_DIRECTORIES`, `GIT_COMMON_DIR`) and sets `GIT_TERMINAL_PROMPT=0`. It detects newly added/modified/renamed arrivals using `git diff --name-only --diff-filter=AMR -z <old_head>..<new_head> -- inbox/`. It never stashes, rebases, resets, force-pulls, or bypasses Git hooks.
3. **Detached, dirty, diverged, and busy vaults fail closed (including `git-locks`).** Before pulling, sync checks the inbox runner lock, voice runner lock, Upkeep claims, and acquires the `git-locks` claim on `.git/` plus affected working-tree paths (when `find_git_locks(root=root)` is available). It releases the `git-locks` claim before handing off to `intake.py:locked_apply()` so the two never contend. Detached HEAD, uncommitted edits, diverged history (including local `commit_pending_work()` commits), or missing upstreams return structured statuses (`busy`, `blocked_detached`, `blocked_dirty`, `blocked_diverged`, `skipped_no_remote`, `error`) without modifying the repository.
4. **No dangling tracked `inbox/` deletions.** Always resolve the inbox directory via `inbox_paths.inbox_dir(root)` (honoring `READER_INBOX=inbox`, where `sweep()` is a no-op). Read-only inbox listing does not move Git-tracked `inbox/` files out of the working tree. Filed tracked arrivals continue to have their deletions committed by `intake.py:apply_plan()`. Deferred, skipped, or failed Git-tracked arrivals must be restored back to `inbox/` after `intake.py` finishes (or never swept until filed; RFC 0009 Q7) so the next `vault_sync` never deadlocks on `blocked_dirty`.
5. **Single shared primitive, opt-in scheduling.** One `vault_sync` module backs `reader inbox --sync`, the web Inbox API (`POST /api/inbox/sync`), and an optional periodic background sync (disabled by default; enabled explicitly per deployment).

## Consequences

- Git-delivered `inbox/` contributions can be fetched, detected, and filed safely without manual `git pull` on the host running Reader.
- Existing local-only, untrusted, and adopted vaults keep zero unexpected Git invocations (consistent with ADR 0009).
- Deferred or failed Git-tracked `inbox/` entries will not leave dangling tracked deletions or deadlock future `--ff-only` pulls.
- `init.py`, `vault_sync.py`, and `intake.py` share one `_git_env()` isolation helper and respect `git-locks`.
- Diverged vaults (including from `commit_pending_work()` or unpushed filing commits) fail closed and require manual resolution until push/sync policy is decided (RFC 0009 Q8).
- Full rollout details, state table, and open review questions (Q1–Q8) live in [RFC 0009](../rfc/0009-vault-git-inbox-sync.md).
