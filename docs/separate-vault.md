# Separate code and private vault

Reader’s Python backend and installed integrations currently require macOS or Linux (POSIX locks, signals, and resource limits). Windows and mobile backend operation are not supported. A Windows executable-path substitution alone is insufficient.

Reader software and private reading material live in independent Git repositories. The code repository starts with fresh history. The vault retains its library history and must only have private remotes. A gitignore rule does not remove tracked content or historical commits.

## Install

From the code checkout, run:

```sh
uv sync --locked
python3 scripts/install.py --vault /path/to/private-vault
npm --prefix plugins/reader ci
npm --prefix plugins/reader run build
npm --prefix plugins/reader run install:vault -- /path/to/private-vault
```

The vault must already contain `library/` and `inbox/`; plugin installation also requires `.obsidian/`. For a new vault, create those directories and use `templates/vault-AGENTS.md` as operating guidance. Installing does not import or move documents. Add `--replace-existing` to migrate this same vault's existing Reader MCP registration and installed skills; unrelated registrations are refused. Restart the MCP client and reload Reader in Obsidian afterward.

The installer records the vault in ignored `.reader/config.json` in the code checkout.

## Which vault a command uses

Set a default vault once and `reader` commands no longer need `--root`:

```sh
reader config vault ~/my-vault
reader search "example"
```

`reader config vault PATH` records the default in your settings directory. `reader config vault` without a path prints the vault a command would use and the rule that selected it, as Listing 1 shows.

```json
{
  "vault": "/srv/reader/my-vault",
  "rule": "user-default",
  "file": "/srv/reader/settings/config.json"
}
```

_Listing 1. Output of `reader config vault` when the default is `/srv/reader/my-vault` and `READER_CONFIG_DIR` is `/srv/reader/settings`. `file` is `null` for the first two rules in Table 1._

Reader takes the vault from the first rule in Table 1 that names one.

| Order | `rule` | Source | Used by |
| --- | --- | --- | --- |
| 1 | `--root` | The `--root PATH` option | `reader` |
| 2 | `READER_ROOT` | The `READER_ROOT` environment variable | `reader`, skill helpers |
| 3 | `user-default` | `config.json` in your settings directory, written by `reader config vault PATH` | `reader`, skill helpers |
| 4 | `checkout` | `.reader/config.json` in the code checkout, written by `scripts/install.py` | `reader` run from that checkout, skill helpers |
| 5 | | The installed Reader service's vault | Skill helpers only |

_Table 1. Vault resolution order. The CLI is `resolve()` in `src/reader_mcp/vault_config.py`; skill helpers are `paths()` in `scripts/reader_paths.py`._

The settings directory is `$READER_CONFIG_DIR` when that is set, otherwise `$XDG_CONFIG_HOME/reader` when `XDG_CONFIG_HOME` is an absolute path, otherwise `~/Library/Application Support/Reader` on macOS and `~/.config/reader` on Linux.

- **No vault from any rule:** the command exits with status 2 and tells you to run `reader init` or pass `--root`.
- **A default whose directory is gone:** the command exits with status 1 and names the settings file. It doesn't fall through to a later rule, which could select a different vault without telling you. Run `reader config vault PATH` again to repair it.
- **A default that is a symbolic link:** Reader records the link and follows it on each command, so repointing the link moves the default.
- **A path that isn't a directory:** `reader config vault PATH` refuses it and leaves the settings file unchanged.
- **Other vaults:** `reader demo` never uses these rules. Reader doesn't search parent directories for a vault, so a command run inside another repository can't select the wrong one. The rationale is in [ADR 0005](decisions/0005-vault-resolution-order.md).

**Which code a skill runs.** When the Reader service (`scripts/reader_service.py install`) serves this repository, the you-got-mail, reader, upkeep and annotation helpers run its smoke-tested live checkout with the service's interpreter (`python -m reader_mcp.cli`, `PYTHONPATH` set to the live `src/`), the same code the web server runs. A skill linked into a developer checkout therefore never runs whatever branch that checkout has out. Set `READER_CODE=/path/to/checkout` to run another checkout on purpose. Without the service, a helper uses its own checkout and `.venv`. Resolution is `runtime()` in `scripts/reader_paths.py`. The MCP registration has an explicit `--root` argument. The plugin installer preserves other plugin settings and records `backendRoot` pointing to the code checkout; the plugin uses that environment while all document and runtime state stays in the open vault. Blank `backendRoot` retains legacy colocated compatibility. Moving code requires rerunning both installers; moving the vault requires reinstalling the MCP binding and reopening the moved vault in Obsidian.

Run `python3 scripts/reader_paths.py` to inspect the binding and `python3 skills/reader/scripts/reader.py search "example" --mode keyword` to exercise it. Upkeep and reflective-reading helpers use the same binding. Run `python3 scripts/install_wide_md.py` from the code checkout to install the pinned formatter into the configured vault's private tooling directory. Existing formatter receipts and search indexes stay in the vault.

## Privacy and recovery

Keep library, catalog, inbox, annotations, engagement, `.obsidian`, runtime caches, private activity, and local configuration out of the code repository. Its ignore rules exclude the standard vault directories. Review every staged path and scan the complete fresh history before making the code repository public. Do not push the old vault history to the code remote.

The vault path can remain unchanged during migration, preserving Obsidian identity and document links. Retain old source/environment copies until the new runtime is verified; these local compatibility copies are not the code development location. Do not delete uncommitted work. To recover, reinstall the prior plugin build and restore the prior Reader MCP/skill destinations from the migration record. Source documents and their receipts are independent of the plugin build.

## Bounded validation

Run `python3 scripts/check_container.py formatter`, then `python3 scripts/check_container.py python` and `python3 scripts/check_container.py node`. `python3 scripts/check_container.py web` runs `tests/*.test.mjs`, then `npm ci`, `npm run check` and `npm run build` for the web controls in the Node image and copies the built `web_ui/controls` back into the checkout. For a focused Python run, name test paths, node IDs or `-k EXPRESSION` after `python`; the full chain still runs every kind without arguments. The runner requires locally available `rust:1.96.0`, `python:3.12-bookworm`, and `node:24.18.0` images. It copies software into isolated workers without mounting the vault or Git checkout. Root filesystems are read-only; kernel-capped temporary filesystems allow 2 GiB for build/dependency data and 1 GiB for test temporary data. Each worker has two CPUs, 4 GiB memory, bounded logs, and a 15-minute timeout. Workers are named after their checkout (`reader-<kind>-checks-<checkout directory>-<path digest>`), so separate worktrees validate side by side; the validation lock serializes workers within one checkout. The Node worker also type-checks, builds and tests the TypeScript port package in `server/`. Owned containers are removed after completion or failure; toolchain images are reused.

When a validation command fails, the runner prints the last 64 KiB of its captured log to standard error and still exits with failure. The complete bounded log remains under `.reader/review/<kind>.log` for local inspection. CI retains the printed tail in its job log even after discarding the runner filesystem.

Host and Docker VM storage must have 50 GiB free. Production resource checks retain that reserve on ordinary filesystems; verified Linux tmpfs filesystems of at most 4 GiB instead reserve one quarter of their capacity, bounded between 16 and 256 MiB. This recognizes actual kernel quotas without accepting an environment flag as enforcement. The pinned Linux formatter is kept in ignored code-local test tooling and is separate from the native formatter installed in the private vault.
