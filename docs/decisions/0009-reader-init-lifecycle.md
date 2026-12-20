# 9. `reader init` vault-creation and adoption lifecycle

Date: 2026-12-20

## Status

Accepted

## Context

Users previously had to create `library/` and `inbox/`, run `git init`, and copy starter templates by hand before opening a vault with `reader web`. The CLI needs a single `reader init [path]` command that produces a usable vault safely from either a checkout or an installed wheel, without altering pre-existing documents or repairing unrecognized data.

## Decision

1. **Bundle templates without duplication.** Hatchling `force-include` packages `templates/voices.read-only.json` and `templates/vault-AGENTS.md` under `reader_mcp/templates/` inside the wheel; `init` prefers the packaged copy and falls back to the checkout copy.
2. **Validate before writing.** Before creating or modifying files, `init` rejects:
   - non-empty directories unless `--adopt` is passed;
   - symlinks at managed starter paths (`library`, `inbox`, `.reader`, `.obsidian`, `voices.json`, `AGENTS.md`, `.gitignore`, `indexes/settings.json`);
   - unrecognized Reader data (`voices.json` validated via `Registry.load()`, `indexes/settings.json` validated via `Browse.settings()`);
   - unreadable user settings (`vault_config.read_default()`);
   - missing Git author or committer identity (for absent targets, only global/system config and environment variables are checked so the caller's repo-local identity is never mistaken for the new vault's identity).
3. **Stage new vaults; index before committing adopted folders.** New or empty targets are built in a temporary sibling directory, indexed (`semantic=False`, requiring `complete` not `False`), committed, and moved into place with `os.replace()`. Non-empty adopted folders are populated in place, indexed first, and only then committed with `git commit --only -- <created_files>` so pre-existing uncommitted work is untouched.
4. **Rollback tracks `.git` ownership immediately.** `git_created` is recorded as soon as `git init` succeeds so a subsequent hook rejection or ignored path removes the newly created `.git` and starter files. Because indexing runs before committing, an indexing failure never leaves tracked deletions behind.
5. **Decoupled adoption and repository trust (`--trust-repo`).** Adoption (`--adopt`) authorizes initializing Reader starter files and building the search index; trust (`--trust-repo`) authorizes executing Git commands against an existing `.git` directory or gitdir pointer file. Existing Git metadata is detected via filesystem checks only (never by inspecting hooks or Git config).

   | Command | Initialize vault | Stage and commit | Run hooks |
   | --- | --- | --- | --- |
   | `reader init` (fresh vault) | Yes | Yes | Yes |
   | `reader init --adopt` (existing repo) | Yes | No | No |
   | `reader init --adopt --trust-repo` | Yes | Yes | Yes |

   Without `--trust-repo`, `init --adopt` invokes zero Git commands, leaves the existing Git metadata and index untouched, prints an informational notice that Git integration was skipped and starter files remain untracked, and exits `0`. With `--trust-repo`, all Git hooks and rollback guarantees remain enabled (no hook bypass). Subsequent Reader commands that run Git against an adopted repository should respect the same explicit trust boundary.
6. **No remotes, no network, no auto-repair.** `init` never configures a Git remote, never downloads models, never repairs unrecognized data, and never starts `reader web` when `--no-open`, `--yes` (matching `[y/N]`), or a non-TTY is active.
7. **Idempotent repeat runs.** An already-initialized vault returns exit code `0` without writing, running Git, or committing, and prints a `reader --root "<path>" web` command (or bare `reader web` when it is the configured default).
